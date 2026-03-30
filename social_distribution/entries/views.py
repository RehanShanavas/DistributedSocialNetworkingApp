import base64

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from api.serializers import CommentLikeSerializer, LikeSerializer
from api.services import (authenticate_remote_node, make_comment_serializer,
                          make_entry_serializer, send_post_request)
from authors.models import Author
from social.models import Follow
from social.services import is_friend

from .forms import CommentForm, EntryForm
from .models import Comment, CommentLike, Entry, Like
from .services import (fanout_comment, fanout_comment_like, fanout_entry,
                       fanout_like, get_entries_for, sync_github_activity)
from api.node_adapters import (
    get_like_payload,
    get_comment_like_payload,
    get_comment_payload_for,
)

# ---------------------------------------------------------------------------
# Stream / home feed
# ---------------------------------------------------------------------------

def entry_list(request):
    """
    Display the home feed.

    - Anonymous users see only PUBLIC, non-deleted entries.
    - Logged-in authors see entries filtered by visibility rules and
      their follow/friend relationships.
    - GitHub activity is synced on each authenticated page load (throttled).
    """
    if not request.user.is_authenticated:
        entries = (
            Entry.objects.filter(visibility="PUBLIC")
            .exclude(visibility="DELETED")
            .order_by("-published")
        )
        return render(request, "main/home.html", {"entries": entries})

    author = get_object_or_404(Author, user=request.user)

    try:
        sync_github_activity(author)
    except Exception:
        pass

    entries = get_entries_for(author)
    return render(request, "main/home.html", {"entries": entries})


# ---------------------------------------------------------------------------
# Entry CRUD
# ---------------------------------------------------------------------------

@login_required
def entry_create(request):
    """
    Create a new entry for the logged-in author, then fan it out to all
    relevant remote follower inboxes.
    """
    author = get_object_or_404(Author, user=request.user)

    if request.method == "POST":
        form = EntryForm(request.POST)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.author = author
            entry.save()

            # Push to remote followers / friends
            try:
                fanout_entry(entry)
            except Exception as exc:
                print(f"entry_create: fanout failed: {exc}")

            return redirect("home")
    else:
        form = EntryForm()

    return render(request, "main/add_entry.html", {"form": form})


@login_required
def entry_edit(request, serial):
    """
    Edit an existing entry (author only).
    Re-fans the updated entry out to every inbox it was previously sent to.
    """
    entry = get_object_or_404(Entry, serial=serial)
    if entry.author.user != request.user:
        raise PermissionDenied

    if request.method == "POST":
        form = EntryForm(request.POST, instance=entry)
        if form.is_valid():
            entry = form.save()

            # Re-distribute the edited entry
            try:
                fanout_entry(entry)
            except Exception as exc:
                print(f"entry_edit: fanout failed: {exc}")

            return redirect("entry_detail", serial=serial)
    else:
        form = EntryForm(instance=entry)

    return render(
        request,
        "main/add_entry.html",
        {"form": form, "editing": True, "entry": entry},
    )


@login_required
def entry_delete(request, serial):
    """
    Soft-delete an entry by setting visibility to "DELETED" (author only).
    Sends the deleted entry to all follower inboxes so remote nodes stop
    showing it.
    """
    entry = get_object_or_404(Entry, serial=serial)
    if entry.author.user != request.user:
        raise PermissionDenied

    if request.method == "POST":
        entry.visibility = "DELETED"
        entry.save()

        # Notify remote followers of the deletion
        try:
            fanout_entry(entry)
        except Exception as exc:
            print(f"entry_delete: fanout failed: {exc}")

        return redirect("home")

    return render(request, "main/entry_confirm_delete.html", {"entry": entry})


# ---------------------------------------------------------------------------
# Entry detail / public view
# ---------------------------------------------------------------------------

def entry_detail(request, serial):
    """
    Display a single entry for authenticated users.
    Enforces visibility rules (friends-only and deleted entries are protected).
    Shows likes, comments, and the comment form.
    """
    if not request.user.is_authenticated:
        return entry_public(request, serial)

    entry = get_object_or_404(Entry, serial=serial)
    author = get_object_or_404(Author, user=request.user)
    is_author = entry.author == author

    if entry.visibility == "DELETED" or (
        entry.visibility == "FRIENDS"
        and not is_author
        and not is_friend(author, entry.author)
    ):
        raise PermissionDenied

    has_liked = Like.objects.filter(entry=entry, author=author).exists()
    like_count = entry.likes.count()
    comments = entry.comments.order_by("-published")
    comment_form = CommentForm()

    liked_comment_serials = set(
        CommentLike.objects.filter(comment__entry=entry, author=author).values_list(
            "comment__serial", flat=True
        )
    )

    return render(
        request,
        "main/entry_detail.html",
        {
            "entry": entry,
            "is_author": is_author,
            "is_anonymous": False,
            "has_liked": has_liked,
            "like_count": like_count,
            "comments": comments,
            "comment_form": comment_form,
            "liked_comment_serials": liked_comment_serials,
        },
    )


def entry_public(request, serial):
    """
    Display a PUBLIC or UNLISTED entry for anonymous (unauthenticated) users.
    FRIENDS and DELETED entries raise PermissionDenied.
    """
    entry = get_object_or_404(Entry, serial=serial)

    if entry.visibility in ("FRIENDS", "DELETED"):
        raise PermissionDenied

    return render(
        request,
        "main/entry_detail.html",
        {
            "entry": entry,
            "is_author": False,
            "is_anonymous": True,
            "has_liked": False,
            "like_count": entry.likes.count(),
            "comments": entry.comments.order_by("published"),
            "comment_form": CommentForm(),
            "liked_comment_serials": set(),
        },
    )


# ---------------------------------------------------------------------------
# Likes
# ---------------------------------------------------------------------------

@login_required
def entry_like(request, serial):
    """
    Toggle a like on an entry.
    If the entry belongs to a remote author, POSTs the like to their inbox.
    Returns JSON with the updated like status and count.
    """
    if request.method != "POST":
        raise PermissionDenied

    entry = get_object_or_404(Entry, serial=serial)
    author = get_object_or_404(Author, user=request.user)
    like, created = Like.objects.get_or_create(entry=entry, author=author)

    if not created:
        like.delete()
        liked = False
    else:
        liked = True
        if entry.author.is_remote:
            inbox_url = entry.author.fqid.rstrip("/") + "/inbox/"
            payload = get_like_payload(like, entry.author.fqid)
            try:
                send_post_request(inbox_url, payload)
            except Exception as exc:
                print(f"entry_like: failed to send like to remote inbox: {exc}")
        else:
            try:
                fanout_like(like)
            except Exception as exc:
                print(f"entry_like: failed to send like to remote inbox: {exc}")

    return JsonResponse({"liked": liked, "count": entry.likes.count()})


@login_required
def comment_like(request, serial):
    """
    Toggle a like on a comment.
    If the comment's entry belongs to a remote author, POSTs the like to their inbox.
    Returns JSON with the updated like status and count.
    """
    if request.method != "POST":
        raise PermissionDenied

    comment = get_object_or_404(Comment, serial=serial)
    author = get_object_or_404(Author, user=request.user)
    like, created = CommentLike.objects.get_or_create(comment=comment, author=author)

    if not created:
        like.delete()
        liked = False
    else:
        liked = True
        if comment.entry.author.is_remote:
            inbox_url = comment.entry.author.fqid.rstrip("/") + "/inbox/"
            payload = get_comment_like_payload(like, comment.entry.author.fqid)
            try:
                send_post_request(inbox_url, payload)
            except Exception as exc:
                print(f"comment_like: failed to send like to remote inbox: {exc}")
        else:
            try:
                fanout_comment_like(like)
            except Exception as exc:
                print(f"comment_like: failed to send comment like to remote inbox: {exc}")

    return JsonResponse({"liked": liked, "count": comment.likes.count()})


# ---------------------------------------------------------------------------
# Comments
# ---------------------------------------------------------------------------

@login_required
def entry_comment(request, serial):
    """
    Add a comment to an entry.
    If the entry belongs to a remote author, POSTs the comment to their inbox.
    """
    entry = get_object_or_404(Entry, serial=serial)
    author = get_object_or_404(Author, user=request.user)

    if request.method == "POST":
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.entry = entry
            comment.author = author
            comment.save()

            if entry.author.is_remote:
                comment_serializer = make_comment_serializer(comment, 1, 5)
                if comment_serializer.is_valid():
                    inbox_url = entry.author.fqid.rstrip("/") + "/inbox/"
                    payload = get_comment_payload_for(comment, dict(comment_serializer.data), entry.author.fqid)
                    try:
                        send_post_request(inbox_url, payload)
                    except Exception as exc:
                        print(
                            f"entry_comment: failed to send comment to remote inbox: {exc} {exc.response.text}"
                        )
            else:
                try:
                    fanout_comment(comment)
                except Exception as exc:
                    print(f"entry_comment: failed to send comment to remote inbox: {exc} {exc.response.text}")

    return redirect("entry_detail", serial=serial)


# ---------------------------------------------------------------------------
# Image serving
# ---------------------------------------------------------------------------

def entry_image(request, serial):
    """
    Serve the raw image bytes for an image-type entry.

    Access rules:
    - Local authenticated users: always allowed.
    - Remote nodes: must present valid HTTP Basic Auth.
    - Anonymous / unauthenticated: denied.

    The entry's content field is expected to hold base64-encoded image data.
    """
    if request.method != "GET":
        raise PermissionDenied

    # Allow local session auth OR valid remote node Basic Auth
    if not request.user.is_authenticated and not authenticate_remote_node(request):
        return HttpResponse(
            "Authentication required.",
            status=401,
            headers={"WWW-Authenticate": 'Basic realm="SocialDistribution"'},
        )

    entry = get_object_or_404(Entry, serial=serial)

    # Only serve entries whose content_type is an image
    if not entry.content_type.startswith("image/"):
        return HttpResponse("Not an image entry.", status=404)

    if entry.visibility == "DELETED":
        return HttpResponse("Entry not found.", status=404)

    try:
        image_bytes = base64.b64decode(entry.content)
    except Exception:
        return HttpResponse("Invalid image data.", status=500)

    return HttpResponse(image_bytes, content_type=entry.content_type)

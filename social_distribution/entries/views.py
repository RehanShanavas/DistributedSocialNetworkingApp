from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpResponse, HttpResponseNotFound, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from api.serializers import CommentLikeSerializer, LikeSerializer
from api.services import (make_comment_serializer, make_entry_serializer,
                          send_post_request)
from authors.models import Author
from social.models import Follow
from social.services import is_friend

from .forms import CommentForm, EntryForm
from .models import Comment, CommentLike, Entry, Like
from .services import get_entries_for, sync_github_activity


def entry_list(request):
    # Display the home feed.
    # Anonymous users see only PUBLIC entries.
    # Logged-in users see entries based on visibility and relationships.
    if not request.user.is_authenticated:
        entries = Entry.objects.filter(
                                       visibility="PUBLIC"
                                      ).order_by("-published")

        return render(request, "main/home.html", {"entries": entries})

    author = get_object_or_404(Author, user=request.user)

    # sync called in entry_list for github
    try:
        sync_github_activity(author)
    except Exception:
        pass

    entries = get_entries_for(author)

    return render(request, "main/home.html", {"entries": entries})

@login_required
def entry_create(request):
    # Create a new entry for the logged-in author.
    # On successful form submission, save and redirect to home.
    author = get_object_or_404(Author, user=request.user)
    if request.method == "POST":
        form = EntryForm(request.POST)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.author = author
            entry.save()
            return redirect("home")
    else:
        form = EntryForm()
    return render(request, "main/add_entry.html", {"form": form})

@login_required
def entry_edit(request, serial):
    # Edit an existing entry.
    # Only the author of the entry is allowed to edit it.
    entry = get_object_or_404(Entry, serial=serial)
    if entry.author.user != request.user:
        raise PermissionDenied
    if request.method == "POST":
        form = EntryForm(request.POST, instance=entry)
        if form.is_valid():
            form.save()
            return redirect("entry_detail", serial=serial)
    else:
        form = EntryForm(instance=entry)
    return render(request, "main/add_entry.html", {"form": form, "editing": True, "entry": entry})

@login_required
def entry_delete(request, serial):
    # Soft-delete an entry by changing its visibility to "DELETED".
    # Only the author can delete their own entry.
    entry = get_object_or_404(Entry, serial=serial)
    if entry.author.user != request.user:
        raise PermissionDenied
    if request.method == "POST":
        entry.visibility = "DELETED"
        entry.save()
        return redirect("home")
    return render(request, "main/entry_confirm_delete.html", {"entry": entry})

def entry_detail(request, serial):
    # Display a single entry for authenticated users.
    # Enforces visibility rules (friends-only and deleted protection).
    # Shows likes, comments, and comment form.
    if not request.user.is_authenticated:
        return entry_public(request, serial)

    entry = get_object_or_404(Entry, serial=serial)

    author = get_object_or_404(Author, user=request.user)
    is_author = (entry.author == author)

    if entry.visibility == "DELETED" or (entry.visibility == "FRIENDS" and
        not is_author and not is_friend(author, entry.author)):
        raise PermissionDenied

    has_liked = Like.objects.filter(entry=entry, author=author).exists()
    like_count = entry.likes.count()
    comments = entry.comments.order_by('-published')
    comment_form = CommentForm()

    #likes for comments
    liked_comment_serials = set(
        CommentLike.objects.filter(comment__entry=entry, author=author)
        .values_list('comment__serial', flat=True)
    )
    return render(request, "main/entry_detail.html", {
        "entry": entry,
        "is_author": is_author,
        "is_anonymous": False,
        "has_liked": has_liked,
        "like_count": like_count,
        "comments": comments,
        "comment_form": comment_form,
        "liked_comment_serials": liked_comment_serials, #comment likes
    })

def entry_public(request, serial):
    # Display a PUBLIC entry for anonymous users.
    # FRIENDS and DELETED entries are not accessible to anonymous users.
    entry = get_object_or_404(Entry, serial=serial)

    if entry.visibility in ("FRIENDS", "DELETED"):
        raise PermissionDenied

    context = {
        "entry": entry,
        "is_author": False,
        "is_anonymous": True,
        "has_liked": False,
        "like_count": entry.likes.count(),
        "comments": entry.comments.order_by('published'),
        "comment_form": CommentForm(),
        "liked_comment_serials": set(),
    }

    return render(request, "main/entry_detail.html", context)

@login_required
def entry_like(request, serial):
    # Toggle like on an entry.
    # If already liked, remove the like.
    # Returns JSON with updated like status and count.
    if request.method == "POST":
        entry = get_object_or_404(Entry, serial=serial)
        author = get_object_or_404(Author, user=request.user)
        like, created = Like.objects.get_or_create(entry=entry, author=author)
        if not created:
            like.delete()
            liked = False
        else:
            liked = True

            if like.entry.author.is_remote:
                like_serializer = LikeSerializer(like)
                send_post_request(like.entry.author.fqid + "inbox",
                                  like_serializer.data)

        return JsonResponse({"liked": liked, "count": entry.likes.count()})
    raise PermissionDenied

@login_required
def entry_comment(request, serial):
    # Add a comment to an entry.
    # Only authenticated users can comment.
    entry = get_object_or_404(Entry, serial=serial)
    author = get_object_or_404(Author, user=request.user)
    if request.method == "POST":
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.entry = entry
            comment.author = author
            comment.save()

            if comment.entry.author.is_remote:
                comment_serializer = make_comment_serializer(comment, 1, 5)

                if comment_serializer.is_valid():
                    send_post_request(comment.entry.author.fqid + "inbox",
                                      comment_serializer.data)

    return redirect("entry_detail", serial=serial)

#need to be logged in, so that I can like a comment
@login_required
def comment_like(request, serial):
    # Toggle like on a comment.
    # If already liked, remove the like.
    # Returns JSON with updated like status and count.
    if request.method == "POST":
        comment = get_object_or_404(Comment, serial=serial)
        author = get_object_or_404(Author, user=request.user)
        like, created = CommentLike.objects.get_or_create(comment=comment, author=author)
        if not created:
            like.delete()
            liked = False
        else:
            liked = True

            if like.comment.entry.author.is_remote:
                like_serializer = CommentLikeSerializer(like)
                send_post_request(like.comment.entry.author.fqid + "inbox",
                                  like_serializer.data)

        return JsonResponse({"liked": liked, "count": comment.likes.count()})
    raise PermissionDenied

def entry_image(request, serial):
    # Serve the image content for an entry.
    # Only allows GET requests.
    if request.method != "GET":
        raise PermissionDenied

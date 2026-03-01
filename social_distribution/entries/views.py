from base64 import b64decode

from authors.models import Author
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpResponse, HttpResponseNotFound, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from social.models import Follow
from social.services import is_friend

from .forms import CommentForm, EntryForm
from .models import Comment, Entry, Like
from .services import get_entries_for


def entry_list(request):
    # Anonymous users and people not logged in should still be able to see
    # public content, but that's it.
    if not request.user.is_authenticated:
        entries = Entry.objects.filter(
                                       visibility="PUBLIC"
                                      ).order_by("-published")

        return render(request, "main/home.html", {"entries": entries})

    author = get_object_or_404(Author, user=request.user)

    entries = get_entries_for(author)

    return render(request, "main/home.html", {"entries": entries})

@login_required
def entry_create(request):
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
    entry = get_object_or_404(Entry, serial=serial)
    if entry.author.user != request.user:
        raise PermissionDenied
    if request.method == "POST":
        entry.visibility = "DELETED"
        entry.save()
        return redirect("home")
    return render(request, "main/entry_confirm_delete.html", {"entry": entry})

def entry_detail(request, serial):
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
    return render(request, "main/entry_detail.html", {
        "entry": entry,
        "is_author": is_author,
        "is_anonymous": False,
        "has_liked": has_liked,
        "like_count": like_count,
        "comments": comments,
        "comment_form": comment_form,
    })

def entry_public(request, serial):
    entry = get_object_or_404(Entry, serial=serial)

    context = {
        "entry": entry,
        "is_author": False,
        "is_anonymous": True,
        "has_liked": False,
        "like_count": entry.likes.count(),
        "comments": entry.comments.order_by('published'),
        "comment_form": CommentForm(),
    }

    return render(request, "main/entry_detail.html", context)

@login_required
def entry_like(request, serial):
    if request.method == "POST":
        entry = get_object_or_404(Entry, serial=serial)
        author = get_object_or_404(Author, user=request.user)
        like, created = Like.objects.get_or_create(entry=entry, author=author)
        if not created:
            like.delete()
            liked = False
        else:
            liked = True
        return JsonResponse({"liked": liked, "count": entry.likes.count()})
    raise PermissionDenied

@login_required
def entry_comment(request, serial):
    entry = get_object_or_404(Entry, serial=serial)
    author = get_object_or_404(Author, user=request.user)
    if request.method == "POST":
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.entry = entry
            comment.author = author
            comment.save()
    return redirect("entry_detail", serial=serial)

def entry_image(request, serial):
    if request.method != "GET":
        raise PermissionDenied

    entry = get_object_or_404(Entry, serial=serial)

    # NOTE: may also want to check user permissions for accessing an image (e.g.
    # it's probably not intended for a user to access images from another user because they
    # know the serial numbers to do it)

    # Both our supported image types (png, jpeg) contain this format for the content type
    if (not ("image" in entry.content_type)  or not ("base64" in entry.content_type)):
        return HttpResponseNotFound()

    # Return the image binary so that it can be decoded at the endpoint into an image
    return HttpResponse(b64decode(entry.content))

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from authors.models import Author
from .models import Entry
from .forms import EntryForm

@login_required
def entry_list(request):
    """Shows all non-deleted entries by the logged-in author."""
    author = get_object_or_404(Author, user=request.user)
    entries = Entry.objects.filter(author=author).exclude(visibility="DELETED").order_by("-published")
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
            return redirect("home")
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
        return redirect("entry_list")
    return render(request, "main/entry_confirm_delete.html", {"entry": entry})

@login_required
def entry_detail(request, serial):
    entry = get_object_or_404(Entry, serial=serial)
    if entry.visibility == "DELETED":
        raise PermissionDenied
    return render(request, "main/entry_detail.html", {"entry": entry})
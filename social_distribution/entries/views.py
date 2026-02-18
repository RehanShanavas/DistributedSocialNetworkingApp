from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from .forms import EntryForm
from authors.models import Author
from .models import Entry

@login_required
def create_entry(request):
    author = Author.objects.get(user=request.user)

    if request.method == "POST":
        form = EntryForm(request.POST)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.author = author
            entry.save()
            return redirect("stream")
    else:
        form = EntryForm()

    return render(request, "entries/create.html", {"form": form})

@login_required
def stream(request):
    author = Author.objects.get(user=request.user)

    entries = Entry.objects.exclude(visibility="DELETED").order_by("-published")

    return render(request, "entries/stream.html", {"entries": entries})

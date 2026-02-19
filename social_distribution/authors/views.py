from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import render, redirect, get_object_or_404

from .forms import SignUpForm
from .models import Author
from entries.models import Entry

def signup_view(request):
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user: User = form.save()

            Author.objects.create(
                user=user,
                display_name=form.cleaned_data["display_name"],
                github=form.cleaned_data.get("github", ""),
                profile_image=form.cleaned_data.get("profile_image", ""),
                description=form.cleaned_data.get("description", ""),
            )

            login(request, user)
            return redirect("home")
    else:
        form = SignUpForm()

    return render(request, "registration/signup.html", {"form": form})

def public_profile_view(request, author_serial):
    author = get_object_or_404(Author, serial=author_serial)

    public_entries = (
        Entry.objects.filter(author=author, visibility="PUBLIC")
        .exclude(visibility="DELETED")
        .order_by("-updated")
    )

    return render(
        request,
        "authors/public_profile.html",
        {"author": author, "public_entries": public_entries},
    )

@login_required
def my_profile_redirect(request):
    try:
        author = request.user.author
    except Author.DoesNotExist:
        # Admin or user without an Author profile: redirect to admin or home
        return redirect("home")
    return redirect("authors:public_profile", author_serial=str(author.serial))

from .forms import AuthorEditForm

@login_required
def edit_profile_view(request):
    author = request.user.author

    if request.method == "POST":
        form = AuthorEditForm(request.POST, instance=author)
        if form.is_valid():
            form.save()
            return redirect("authors:public_profile", author_serial=str(author.serial))
    else:
        form = AuthorEditForm(instance=author)

    return render(request, "authors/edit_profile.html", {"form": form})
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from entries.models import Entry
from social.services import is_friend
from social.models import Follow

from .forms import SignUpForm
from .models import Author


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

            return redirect("/accounts/login/")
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

    follow_status = "NONE"
    is_me = False
    friend = False

    if request.user.is_authenticated:
        try:
            me = request.user.author
            is_me = me == author

            follow = Follow.objects.filter(actor=me, target=author).first()

            if follow:
                follow_status = follow.status  

            friend = is_friend(me, author)
        except Author.DoesNotExist:
            pass

    return render(
        request,
        "authors/public_profile.html",
        {
            "author": author,
            "public_entries": public_entries,
            "is_me": is_me,
            "follow_status": follow_status,
            "is_friend": friend,
        },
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


def search_view(request):
    query = request.GET.get("q", "").strip()

    print("SEARCH QUERY:", query)

    print("ALL AUTHORS:", list(Author.objects.values_list("display_name", flat=True)))

    users = []
    if query:
        users = Author.objects.filter(display_name__icontains=query)

    return render(request, "main/search.html", {"users": users, "query": query})

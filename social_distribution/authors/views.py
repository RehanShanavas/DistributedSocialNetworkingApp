from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

import requests as _requests

from entries.models import Entry
from social.models import Follow
from social.services import is_friend

from .forms import AuthorEditForm, SignUpForm
from .models import Author
from .services import create_author_fqid


def signup_view(request):
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            author = Author(
                user=user,
                display_name=form.cleaned_data["display_name"],
                github=form.cleaned_data.get("github", ""),
                profile_image=form.cleaned_data.get("profile_image", ""),
                description=form.cleaned_data.get("description", ""),
            )
            author.fqid = create_author_fqid(request, author)
            author.save()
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
            me = Author.objects.get(user=request.user)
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
        author = Author.objects.get(user=request.user)
    except Author.DoesNotExist:
        return redirect("home")
    return redirect("authors:public_profile", author_serial=str(author.serial))


@login_required
def edit_profile_view(request):
    author = Author.objects.get(user=request.user)
    if request.method == "POST":
        form = AuthorEditForm(request.POST, instance=author)
        if form.is_valid():
            form.save()
            return redirect("authors:public_profile", author_serial=str(author.serial))
    else:
        form = AuthorEditForm(instance=author)
    return render(request, "authors/edit_profile.html", {"form": form})


def search_view(request):
    """
    Search for authors by display name.

    - Always searches local authors.
    - If the user is authenticated and nodes are connected, also queries
      each enabled remote node's /api/authors/?search=<query> endpoint
      and merges the results, creating local stubs for any new remote authors.
    """
    query = request.GET.get("q", "").strip()

    # --- Local results ---
    local_users = []
    if query:
        local_users = list(
            Author.objects.filter(display_name__icontains=query)
        )

    # --- Remote results (only when logged in and a query is present) ---
    remote_users = []
    remote_errors = []

    if query and request.user.is_authenticated:
        from nodes.models import RemoteNode
        from requests.auth import HTTPBasicAuth

        for node in RemoteNode.objects.filter(is_enabled=True):
            node_url = node.url.rstrip("/")
            search_url = f"{node_url}/api/authors/?search={query}"
            try:
                # (connect_timeout, read_timeout) — cold Heroku dynos need 20s read
                TIMEOUT = (5, 20)
                resp = _requests.get(
                    search_url,
                    auth=HTTPBasicAuth(node.username, node.password),
                    timeout=TIMEOUT,
                )
                if resp.status_code == 401:
                    # Node doesn't accept our credentials for this endpoint —
                    # try without auth (many nodes expose /api/authors/ publicly)
                    resp = _requests.get(search_url, timeout=TIMEOUT)
                elif resp.status_code != 200:
                    resp = _requests.get(search_url, timeout=TIMEOUT)

                if resp.status_code == 200:
                    data = resp.json()
                    # Handle every possible response shape:
                    # - plain list:            [{"id": ...}, ...]
                    # - {"items": [...]}
                    # - {"authors": [...]}
                    # - {"src": [...]}
                    # - {"results": [...]}     (DRF default pagination)
                    if isinstance(data, list):
                        authors_json = data
                    elif isinstance(data, dict):
                        authors_json = (
                            data.get("items") or
                            data.get("authors") or
                            data.get("src") or
                            data.get("results") or
                            []
                        )
                    else:
                        authors_json = []
                    for a in authors_json:
                        fqid = a.get("id") or a.get("fqid")
                        if not fqid:
                            continue
                        fqid = fqid.rstrip("/") + "/"
                        # Skip if this is actually a local author
                        if Author.objects.filter(fqid=fqid, is_remote=False).exists():
                            continue
                        # Create or update the local stub
                        if not Author.objects.filter(fqid=fqid).exists():
                            import uuid as _uuid
                            ghost = User.objects.create_user(
                                username=f"remote_{_uuid.uuid4().hex[:10]}",
                                password=_uuid.uuid4().hex,
                            )
                            stub = Author(
                                user=ghost,
                                display_name=a.get("displayName", "Remote Author"),
                                github=a.get("github", ""),
                                profile_image=a.get("profileImage", ""),
                                description=a.get("description", ""),
                                is_remote=True,
                                fqid=fqid,
                            )
                            stub.save()
                            remote_users.append(stub)
                        else:
                            remote_users.append(Author.objects.get(fqid=fqid))

            except Exception as exc:
                remote_errors.append(f"{node.url}: {exc}")

    # Merge — exclude remote authors already in local results
    local_fqids = {u.fqid for u in local_users}
    merged_remote = [u for u in remote_users if u.fqid not in local_fqids]

    return render(request, "main/search.html", {
        "users": local_users,
        "remote_users": merged_remote,
        "remote_errors": remote_errors,
        "query": query,
    })
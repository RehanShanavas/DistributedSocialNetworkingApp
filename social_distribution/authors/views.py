import uuid as _uuid
from urllib.parse import urlparse

import requests as _requests
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from requests.auth import HTTPBasicAuth

from api.node_adapters import format_fqid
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

        if author.is_remote:
            from api.services import get_field_from_json, send_get_request
            try:
                # NOTE: compatible with mintcream. Adjustments for others may be needed depending
                # on types of auth conditions and such.
                update_response = _requests.get(author.fqid, timeout=10)
                response_json = update_response.json()
                author.display_name = get_field_from_json(response_json, ["display_name", "displayName"])
                author.description = get_field_from_json(response_json, ["description"])
                author.github = get_field_from_json(response_json, ["github"])
                author.profile_image = get_field_from_json(response_json, ["profile_image", "profileImage"])
                author.save()
            except Exception as exc:
                print(f"Unable to retrieve updated author information for {author.fqid} {exc.response.text}.")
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
    Search authors by display name.

    Local results: only is_remote=False authors on this node.

    Remote results: queried LIVE from each connected node on every search.
    Remote authors are NEVER saved to the database here — they are passed
    directly to the template as plain dicts so the Follow button can use
    the real fqid from the remote node.

    This prevents:
    - localhost fqids being saved as remote stubs
    - remote authors appearing under "On this node"
    - stale stubs accumulating in the database
    """
    query = request.GET.get("q", "").strip()

    # --- Local results: only real authors on this node ---
    local_users = []
    if query:
        local_users = list(
            Author.objects.filter(
                display_name__icontains=query,
                is_remote=False,
            )
        )

    # --- Remote results: live query, no DB writes ---
    remote_authors = []   # list of plain dicts, NOT Author model instances
    remote_errors = []

    if query and request.user.is_authenticated:
        from nodes.models import RemoteNode

        # The host of this node — used to skip authors that belong here
        own_host = request.get_host()
        # Also cover the case where our fqid uses http:// locally
        own_hosts = {own_host, own_host.replace("https://", "").replace("http://", "")}

        TIMEOUT = (5, 20)  # (connect, read) — cold Heroku dynos need long read

        for node in RemoteNode.objects.filter(is_enabled=True):
            node_url = node.url.rstrip("/")
            search_url = f"{node_url}/api/authors/?search={query}"
            try:
                # Try with auth first, fall back to no-auth
                resp = _requests.get(
                    search_url,
                    auth=HTTPBasicAuth(node.username, node.password),
                    timeout=TIMEOUT,
                )
                if resp.status_code in (401, 403):
                    resp = _requests.get(search_url, timeout=TIMEOUT)

                if resp.status_code != 200:
                    continue

                data = resp.json()

                # Handle every response shape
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
                    continue

                for a in authors_json:
                    raw_fqid = a.get("id") or a.get("fqid") or ""
                    if not raw_fqid:
                        continue

                    parsed = urlparse(raw_fqid)

                    # Extract author UUID safely
                    parts = raw_fqid.rstrip("/").split("/")
                    author_id = parts[-1] if parts[-1] else parts[-2]

                    # FIX: handle broken localhost fqids
                    if parsed.hostname in ("localhost", "127.0.0.1"):
                        fqid = f"{node_url}/api/authors/{author_id}"
                    else:
                        fqid = format_fqid(raw_fqid)

                    # Skip if this author belongs to our own node
                    if any(h in fqid for h in own_hosts):
                        continue

                    # Skip if we already know this as a local (non-remote) author
                    if Author.objects.filter(fqid=fqid, is_remote=False).exists():
                        continue

                    # Pass as a plain dict — do NOT save to DB
                    remote_authors.append({
                        "fqid": fqid,
                        "display_name": a.get("displayName") or a.get("display_name") or "Remote Author",
                        "profile_image": a.get("profileImage") or a.get("profile_image") or "",
                        "github": a.get("github") or "",
                        "description": a.get("description") or "",
                        "node_url": node_url,
                    })

            except Exception as exc:
                remote_errors.append(f"{node.url}: {exc}")

    # Deduplicate remote results by fqid
    seen = set()
    deduped_remote = []
    for a in remote_authors:
        if a["fqid"] not in seen:
            seen.add(a["fqid"])
            deduped_remote.append(a)

    return render(request, "main/search.html", {
        "users": local_users,
        "remote_users": deduped_remote,
        "remote_errors": remote_errors,
        "query": query,
    })

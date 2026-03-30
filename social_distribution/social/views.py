import uuid

import requests as _requests
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from api.services import send_get_request, send_post_request
from authors.models import Author

from .models import Follow

# ---------------------------------------------------------------------------
# Remote author refresh helper
# ---------------------------------------------------------------------------

def _refresh_remote_authors(authors):
    """
    For each remote Author in the list, fetch their profile from their node
    and update display_name, profile_image, github, and description locally.

    Tries authenticated first (send_get_request uses configured node creds),
    then falls back to unauthenticated — same pattern as follow_by_url.
    Failures are swallowed silently so a slow or dead node never breaks the page.
    """
    from api.services import get_field_from_json

    for author in authors:
        if not author.is_remote or not author.fqid:
            continue

        url = author.fqid.rstrip("/") + "/"
        data = None
        for use_auth in (True, False):
            try:
                resp = send_get_request(url) if use_auth else _requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    break
            except Exception:
                continue

        if not data:
            print(f"_refresh_remote_authors: could not fetch {url}")
            continue

        try:
            author.display_name  = get_field_from_json(data, ["display_name", "displayName"]) or author.display_name
            author.description   = get_field_from_json(data, ["description"])   or author.description
            author.github        = get_field_from_json(data, ["github"])        or author.github
            author.profile_image = get_field_from_json(data, ["profile_image", "profileImage"]) or author.profile_image
            author.save(update_fields=["display_name", "description", "github", "profile_image"])
        except Exception as exc:
            print(f"_refresh_remote_authors: could not save {url}: {exc}")


# ---------------------------------------------------------------------------
# Follow / unfollow
# ---------------------------------------------------------------------------

@login_required
def send_follow_request(request, author_serial):
    actor = Author.objects.get(user=request.user)
    target = get_object_or_404(Author, serial=author_serial)

    if actor == target:
        return redirect("home")

    follow, created = Follow.objects.get_or_create(
        actor=actor,
        target=target,
        defaults={"status": "PENDING"},
    )
    if not created:
        follow.status = "PENDING"
        follow.save()

    if target.is_remote:
        from api.node_adapters import get_follow_payload
        try:
            send_post_request(
                target.fqid.rstrip("/") + "/inbox/",
                get_follow_payload(actor, target),
            )
        except Exception as exc:
            print(f"send_follow_request: failed to deliver to remote inbox: {exc}")

    return redirect("home")


@login_required
def approve_follow(request, follow_id):
    follow = get_object_or_404(Follow, id=follow_id)

    if follow.target.user != request.user:
        return redirect("home")

    follow.status = "ACCEPTED"
    follow.save()

    if follow.actor.is_remote:
        from api.node_adapters import get_accept_payload
        payload = get_accept_payload(follow.target, follow)
        try:
            send_post_request(
                follow.actor.fqid.rstrip("/") + "/inbox/",
                payload,
            )
        except Exception as exc:
            follow.status = "PENDING"
            follow.save()
            print(f"approve_follow: failed to notify remote actor: {exc}")

    return redirect("follow_requests")


@login_required
def reject_follow(request, follow_id):
    follow = get_object_or_404(Follow, id=follow_id)

    if follow.target.user != request.user:
        return redirect("home")

    follow.status = "REJECTED"
    follow.save()

    if follow.actor.is_remote:
        from api.node_adapters import get_reject_payload
        payload = get_reject_payload(follow.target, follow)
        try:
            send_post_request(
                follow.actor.fqid.rstrip("/") + "/inbox/",
                payload,
            )
        except Exception as exc:
            follow.status = "PENDING"
            follow.save()
            print(f"reject_follow: failed to notify remote actor: {exc}")

    return redirect("follow_requests")


@login_required
def unfollow(request, author_serial):
    actor = Author.objects.get(user=request.user)
    target = get_object_or_404(Author, serial=author_serial)

    follow = Follow.objects.filter(actor=actor, target=target).first()

    if follow and target.is_remote:
        from api.node_adapters import get_reject_payload
        payload = get_reject_payload(actor, follow)
        try:
            resp = send_post_request(
                target.fqid.rstrip("/") + "/inbox/",
                payload,
            )
            print(f"unfollow: response {resp.status_code}")
        except Exception as exc:
            print(f"unfollow: failed to notify remote node: {exc}")

    Follow.objects.filter(actor=actor, target=target).delete()

    return redirect("home")


@login_required
def cancel_request(request, author_serial):
    actor = Author.objects.get(user=request.user)
    target = get_object_or_404(Author, serial=author_serial)

    Follow.objects.filter(actor=actor, target=target, status="PENDING").delete()

    return redirect("authors:public_profile", author_serial=author_serial)


# ---------------------------------------------------------------------------
# Toggle (AJAX-friendly)
# ---------------------------------------------------------------------------

@login_required
def toggle_follow(request, author_serial):
    actor = Author.objects.get(user=request.user)
    target = get_object_or_404(Author, serial=author_serial)

    follow = Follow.objects.filter(actor=actor, target=target).first()

    if follow:
        if follow.status in ("ACCEPTED", "PENDING"):
            if target.is_remote:
                from api.node_adapters import get_reject_payload
                payload = get_reject_payload(actor, follow)
                try:
                    send_post_request(
                        target.fqid.rstrip("/") + "/inbox/",
                        payload,
                    )
                except Exception as exc:
                    print(f"toggle_follow: failed to notify remote node: {exc}, {exc.response.text}")
            follow.delete()
            return JsonResponse({"status": "NONE"})
        elif follow.status == "REJECTED":
            follow.status = "PENDING"
            follow.save()
            _try_send_follow_remote(follow, target)
            return JsonResponse({"status": "PENDING"})
    else:
        follow = Follow.objects.create(actor=actor, target=target, status="PENDING")
        _try_send_follow_remote(follow, target)
        return JsonResponse({"status": "PENDING"})

    return JsonResponse({"status": "NONE"})


def _try_send_follow_remote(follow: Follow, target: Author) -> None:
    if not target.is_remote:
        return
    from api.node_adapters import get_follow_payload
    try:
        send_post_request(
            target.fqid.rstrip("/") + "/inbox/",
            get_follow_payload(follow.actor, target),
        )
    except Exception as exc:
        print(f"_try_send_follow_remote: failed for {target.fqid}: {exc}")


# ---------------------------------------------------------------------------
# List / management views
# ---------------------------------------------------------------------------

@login_required
def follow_requests_view(request):
    me = Author.objects.get(user=request.user)
    pending = Follow.objects.filter(
        target=me, status="PENDING"
    ).select_related("actor")

    _refresh_remote_authors([f.actor for f in pending])

    return render(request, "social/follow_requests.html", {"requests": pending})


@login_required
def followers_view(request):
    me = Author.objects.get(user=request.user)
    followers = Follow.objects.filter(
        target=me, status="ACCEPTED"
    ).select_related("actor")

    _refresh_remote_authors([f.actor for f in followers])

    return render(request, "social/followers.html", {"followers": followers})


@login_required
def following_view(request):
    me = Author.objects.get(user=request.user)
    following = Follow.objects.filter(
        actor=me, status="ACCEPTED"
    ).select_related("target")

    _refresh_remote_authors([f.target for f in following])

    return render(request, "social/following.html", {"following": following})


@login_required
def friends_view(request):
    me = Author.objects.get(user=request.user)
    following_me_ids = Follow.objects.filter(
        target=me, status="ACCEPTED"
    ).values_list("actor", flat=True)
    friends = Follow.objects.filter(
        actor=me, status="ACCEPTED", target__in=following_me_ids
    ).select_related("target")

    _refresh_remote_authors([f.target for f in friends])

    return render(request, "social/friends.html", {"friends": friends})


# ---------------------------------------------------------------------------
# Remote follow by URL
# ---------------------------------------------------------------------------

@login_required
def follow_by_url(request):
    from api.node_adapters import format_fqid

    if request.method != "POST":
        return redirect("search")

    raw_url = request.POST.get("author_url", "").strip()
    print("RAW URL:", raw_url)
    if not raw_url:
        return redirect("search")

    author_url = raw_url.rstrip("/") + "/"
    author_url = author_url.replace("http://", "https://")

    actor = Author.objects.get(user=request.user)

    if actor.fqid == format_fqid(author_url):
        return render(request, "main/search.html", {
            "follow_error": "You cannot follow yourself.",
            "query": "",
            "users": [],
        })

    import requests as _requests
    data = None
    for use_auth in (False, True):
        print(author_url, use_auth)
        try:
            if use_auth:
                resp = send_get_request(author_url)
            else:
                resp = _requests.get(author_url, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                break
        except Exception:
            continue

    if data is None:
        return render(request, "main/search.html", {
            "follow_error": (
                "Could not fetch that author profile. "
                "Check the URL is correct and the node is reachable. "
                "If the node requires auth, make sure you have added it "
                "as an outgoing node in /nodes/ with correct credentials."
            ),
            "query": "",
            "users": [],
        })

    existing = Author.objects.filter(fqid=format_fqid(author_url)).first()
    if existing:
        existing.display_name = data.get("displayName") or existing.display_name
        existing.github = data.get("github") or ""
        existing.profile_image = data.get("profileImage") or ""
        existing.description = data.get("description") or ""
        existing.is_remote = True
        existing.save()
        remote = existing
    else:
        ghost_username = f"remote_{uuid.uuid4().hex[:10]}"
        ghost_user = User.objects.create_user(
            username=ghost_username,
            password=uuid.uuid4().hex,
        )
        remote = Author(
            user=ghost_user,
            display_name=data.get("displayName") or "Remote Author",
            github=data.get("github") or "",
            profile_image=data.get("profileImage") or "",
            description=data.get("description") or "",
            is_remote=True,
            fqid=format_fqid(author_url),
        )
        remote.save()

    follow, created = Follow.objects.get_or_create(
        actor=actor,
        target=remote,
        defaults={"status": "PENDING"},
    )
    # FIX: Added check that stops follow requests from being resent
    if not created and follow.status != "ACCEPTED":
        follow.status = "PENDING"
        follow.save()

    inbox_url = author_url.rstrip("/") + "/inbox/"
    delivery_error = None
    error_reason = None
    from api.node_adapters import get_follow_payload
    payload = get_follow_payload(actor, remote)
    try:
        send_post_request(inbox_url, payload)
    except Exception as exc:
        delivery_error = str(exc)
        error_reason = exc.response.text
        print(f"follow_by_url: inbox delivery failed to {inbox_url}: {exc}")

    if delivery_error:
        return render(request, "main/search.html", {
            "follow_error": (
                f"Follow request created locally but could not be delivered to "
                f"{data.get('displayName', author_url)}'s inbox: {delivery_error}. {error_reason}"
                f"Check that your outgoing node credentials for their node are correct in /nodes/."
            ),
            "query": "",
            "users": [],
        })

    return render(request, "main/search.html", {
        "follow_success": f"Follow request sent to {data.get('displayName', author_url)}!",
        "query": "",
        "users": [],
    })

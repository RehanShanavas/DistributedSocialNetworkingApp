import uuid

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from api.serializers import FollowSerializer
from api.services import send_get_request, send_post_request
from authors.models import Author

from .models import Follow


# ---------------------------------------------------------------------------
# Follow / unfollow
# ---------------------------------------------------------------------------

@login_required
def send_follow_request(request, author_serial):
    """
    Send a follow request from the logged-in user to another author.

    - If no relationship exists, creates a new PENDING follow.
    - If one already exists, resets it to PENDING.
    - Always attempts to deliver the follow to a remote node if the target
      author lives on one.
    """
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

    # Always send remotely regardless of whether it was newly created.
    if target.is_remote:
        serialized_follow = FollowSerializer(follow)
        try:
            send_post_request(
                target.fqid.rstrip("/") + "/inbox/",
                serialized_follow.data,
            )
        except Exception as exc:
            print(f"send_follow_request: failed to deliver to remote inbox: {exc}")

    return redirect("home")


@login_required
def approve_follow(request, follow_id):
    """
    Approve a pending follow request.
    Only the target (receiver) of the request may approve it.
    If the requesting author is remote, sends an acceptance notification to
    their inbox so their node can update the follow state.
    """
    follow = get_object_or_404(Follow, id=follow_id)

    if follow.target.user != request.user:
        return redirect("home")

    follow.status = "ACCEPTED"
    follow.save()

    if follow.actor.is_remote:
        payload = {
            "type": "Accept",
            "actor": follow.target.fqid,
            "object": {
                "type": "Follow",
                "actor": follow.actor.fqid,
                "object": follow.target.fqid,
            }
        }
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
    """
    Reject a pending follow request.
    Only the target (receiver) of the request may reject it.
    """
    follow = get_object_or_404(Follow, id=follow_id)

    if follow.target.user != request.user:
        return redirect("home")

    follow.status = "REJECTED"
    follow.save()

    if follow.actor.is_remote:
        payload = {
            "type": "Reject",
            "actor": follow.target.fqid,
            "object": {
                "type": "Follow",
                "actor": follow.actor.fqid,
                "object": follow.target.fqid,
            }
        }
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
        payload = {
            "type": "Reject",
            "actor": actor.fqid,
            "object": {
                "type": "Follow",
                "actor": actor.fqid,
                "object": target.fqid,
            }
        }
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
    """
    Cancel a PENDING follow request that the logged-in user sent.
    """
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
            # Notify remote node before deleting
            if target.is_remote:
                payload = {
                    "type": "Reject",
                    "actor": actor.fqid,
                    "object": {
                        "type": "Follow",
                        "actor": actor.fqid,
                        "object": target.fqid,
                    }
                }
                try:
                    send_post_request(
                        target.fqid.rstrip("/") + "/inbox/",
                        payload,
                    )
                except Exception as exc:
                    print(f"toggle_follow: failed to notify remote node: {exc}")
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
    """Send a follow object to the target's remote inbox (best-effort)."""
    if not target.is_remote:
        return
    serialized = FollowSerializer(follow)
    try:
        send_post_request(
            target.fqid.rstrip("/") + "/inbox/",
            serialized.data,
        )
    except Exception as exc:
        print(f"_try_send_follow_remote: failed for {target.fqid}: {exc}")


# ---------------------------------------------------------------------------
# List / management views
# ---------------------------------------------------------------------------

@login_required
def follow_requests_view(request):
    """Display all PENDING follow requests for the logged-in author."""
    me = Author.objects.get(user=request.user)
    pending = Follow.objects.filter(
        target=me, status="PENDING"
    ).select_related("actor")
    return render(request, "social/follow_requests.html", {"requests": pending})


@login_required
def followers_view(request):
    """Display all authors who are following the logged-in author (ACCEPTED only)."""
    me = Author.objects.get(user=request.user)
    followers = Follow.objects.filter(
        target=me, status="ACCEPTED"
    ).select_related("actor")
    return render(request, "social/followers.html", {"followers": followers})


@login_required
def following_view(request):
    """Display all authors the logged-in author is following (ACCEPTED only)."""
    me = Author.objects.get(user=request.user)
    following = Follow.objects.filter(
        actor=me, status="ACCEPTED"
    ).select_related("target")
    return render(request, "social/following.html", {"following": following})


@login_required
def friends_view(request):
    """Display all mutual followers (friends) of the logged-in author."""
    me = Author.objects.get(user=request.user)
    following_me_ids = Follow.objects.filter(
        target=me, status="ACCEPTED"
    ).values_list("actor", flat=True)
    friends = Follow.objects.filter(
        actor=me, status="ACCEPTED", target__in=following_me_ids
    ).select_related("target")
    return render(request, "social/friends.html", {"friends": friends})


# ---------------------------------------------------------------------------
# Remote follow by URL
# ---------------------------------------------------------------------------

@login_required
def follow_by_url(request):
    """
    Allow a user to follow a remote author by entering their full API URL.

    Steps:
    1. Fetch the remote author's profile JSON from their URL.
    2. Create a local Author stub for them if one doesn't exist.
    3. Create a PENDING Follow and POST it to the remote inbox.
    4. Redirect back to search with a success or error message.
    """
    if request.method != "POST":
        return redirect("search")

    raw_url = request.POST.get("author_url", "").strip()
    print("RAW URL:",raw_url)
    if not raw_url:
        return redirect("search")

    # Normalise: ensure trailing slash and always use https
    # (http fqids from remote nodes cause SSL redirect failures on Heroku)
    author_url = raw_url.rstrip("/") + "/"
    author_url = author_url.replace("http://", "https://")

    actor = Author.objects.get(user=request.user)

    # Don't follow yourself
    if actor.fqid == author_url:
        return render(request, "main/search.html", {
            "follow_error": "You cannot follow yourself.",
            "query": "",
            "users": [],
        })

    # Fetch the remote author profile.
    # Try unauthenticated first (public endpoint on most nodes).
    # Fall back to node-to-node Basic Auth if that fails (some nodes require it).
    import requests as _requests
    data = None
    for use_auth in (False, True):
        print(author_url,use_auth)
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

    # Create or update the local stub for this remote author.
    # We always need a local Author record to create a Follow relationship.
    # The fqid here comes from the real remote node so it will have the
    # correct Heroku URL, never localhost.
    existing = Author.objects.filter(fqid=author_url).first()
    if existing:
        # Update display info in case it changed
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
            fqid=author_url,
        )
        remote.save()

    # Create or reset the follow
    follow, created = Follow.objects.get_or_create(
        actor=actor,
        target=remote,
        defaults={"status": "PENDING"},
    )
    if not created:
        follow.status = "PENDING"
        follow.save()

    # Deliver to remote inbox.
    # author_url already ends with "/" so inbox_url = ".../authors/uuid/inbox"
    inbox_url = author_url.rstrip("/") + "/inbox/"
    delivery_error = None
    try:
        send_post_request(inbox_url, FollowSerializer(follow).data)
    except Exception as exc:
        delivery_error = str(exc)
        print(f"follow_by_url: inbox delivery failed to {inbox_url}: {exc}")

    if delivery_error:
        return render(request, "main/search.html", {
            "follow_error": (
                f"Follow request created locally but could not be delivered to "
                f"{data.get('displayName', author_url)}'s inbox: {delivery_error}. "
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
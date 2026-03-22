from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from api.serializers import FollowSerializer
from api.services import get_auth, send_post_request
from authors.models import Author

from .models import Follow


@login_required
def send_follow_request(request, author_serial):
    # Send a follow request from the logged-in user to another author.
    # If a follow relationship already exists, reset it to PENDING.

    actor = Author.objects.get(user=request.user)
    target = get_object_or_404(Author, serial=author_serial)

    if actor == target:
        return redirect("home")

    follow, created =Follow.objects.get_or_create(
        actor=actor,
        target=target,
        defaults={"status": "PENDING"}
    )
    if not created:
        follow.status = "PENDING"
        follow.save()

        if follow.target.is_remote:
            serialized_follow = FollowSerializer(follow)

            try:
                send_post_request(follow.target.fqid + "inbox",
                                  serialized_follow.data)
            except Exception:
                print("Unable to send pending request remotely.")

    return redirect("home")

@login_required
def approve_follow(request, follow_id):
    # Approve a pending follow request.
    # Only the target (receiver) of the request can approve it.

    follow = get_object_or_404(Follow, id=follow_id)

    # only target can approve
    if follow.target.user != request.user:
        return redirect("home")

    follow.status = "ACCEPTED"
    follow.save()

    if follow.actor.is_remote:
        serialized_follow = FollowSerializer(follow)

        try:
            send_post_request(follow.actor.fqid + "inbox",
                              serialized_follow.data)
        except Exception:
            follow.status = "PENDING"
            follow.save()

    return redirect("follow_requests")

@login_required
def reject_follow(request, follow_id):
    # Reject a pending follow request.
    # Only the target (receiver) of the request can reject it.

    follow = get_object_or_404(Follow, id=follow_id)

    if follow.target.user != request.user:
        return redirect("home")

    follow.status = "REJECTED"
    follow.save()

    if follow.actor.is_remote:
        serialized_follow = FollowSerializer(follow)

        try:
            send_post_request(follow.actor.fqid + "inbox",
                              serialized_follow.data)
        except Exception:
            follow.status = "PENDING"
            follow.save()

    return redirect("follow_requests")


@login_required
def unfollow(request, author_serial):
    # Remove an existing follow relationship between the logged-in user and the target author.

    actor = Author.objects.get(user=request.user)
    target = get_object_or_404(Author, serial=author_serial)

    Follow.objects.filter(actor=actor, target=target).delete()

    return redirect("home")



@login_required
def follow_requests_view(request):
    # Display all pending follow requests for the logged-in author.

    me = Author.objects.get(user=request.user)

    requests = Follow.objects.filter(
        target=me,
        status="PENDING"
    ).select_related("actor")

    return render(
        request,
        "social/follow_requests.html",
        {"requests": requests}
    )
    
@login_required
def followers_view(request):
    # Display all authors who are following the logged-in author (accepted requests only).

    me = Author.objects.get(user=request.user)

    followers = Follow.objects.filter(
        target=me,
        status="ACCEPTED"
    ).select_related("actor")

    return render(
        request,
        "social/followers.html",
        {"followers": followers}
    )

@login_required
def following_view(request):
    # Display all authors the logged-in author is currently following (accepted only).

    me = Author.objects.get(user=request.user)

    following = Follow.objects.filter(
        actor=me,
        status="ACCEPTED"
    ).select_related("target")

    return render(
        request,
        "social/following.html",
        {"following": following}
    )
    
@login_required
def cancel_request(request, author_serial):
    # Cancel a previously sent follow request that is still pending.

    actor = Author.objects.get(user=request.user)
    target = get_object_or_404(Author, serial=author_serial)

    Follow.objects.filter(
        actor=actor,
        target=target,
        status="PENDING"
    ).delete()

    return redirect("authors:public_profile", author_serial=author_serial)

@login_required
def friends_view(request):
    # Display all mutual followers (friends) of the logged-in author.

    me = Author.objects.get(user=request.user)

    following_me_ids = Follow.objects.filter(
        target=me, status="ACCEPTED"
    ).values_list('actor', flat=True)

    friends = Follow.objects.filter(
        actor=me,
        status="ACCEPTED",
        target__in=following_me_ids
    ).select_related("target")

    return render(request, "social/friends.html", {"friends": friends})


@login_required
def toggle_follow(request, author_serial):
    # Toggle follow status between the logged-in user and the target author.
    # If already following or pending, remove the relationship.
    # If no relationship exists, create a new PENDING follow request.

    actor = Author.objects.get(user=request.user)
    target = get_object_or_404(Author, serial=author_serial)

    follow = Follow.objects.filter(actor=actor, target=target).first()

    if follow:
        if follow.status == "ACCEPTED":
            follow.delete()
            return JsonResponse({"status": "NONE"})
        elif follow.status == "PENDING":
            follow.delete()
            return JsonResponse({"status": "NONE"})
        elif follow.status == "REJECTED":
            follow.status = "PENDING"
            follow.save()
            return JsonResponse({"status": "PENDING"})
    else:
        follow = Follow(actor=actor, target=target, status="PENDING")
        follow.save()

        if follow.target.is_remote:
            serialized_follow = FollowSerializer(follow)

            try:
                send_post_request(follow.target.fqid + "inbox",
                                  serialized_follow.data)
            except Exception:
                print("Unable to send pending request remotely.")

        return JsonResponse({"status": "PENDING"})

    return JsonResponse({"status": "NONE"})

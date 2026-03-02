from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from authors.models import Author
from .models import Follow
from django.http import JsonResponse


@login_required
def send_follow_request(request, author_serial):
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
    
    return redirect("home")

@login_required
def approve_follow(request, follow_id):
    follow = get_object_or_404(Follow, id=follow_id)

    # only target can approve
    if follow.target.user != request.user:
        return redirect("home")

    follow.status = "ACCEPTED"
    follow.save()

    return redirect("follow_requests")

@login_required
def reject_follow(request, follow_id):
    follow = get_object_or_404(Follow, id=follow_id)

    if follow.target.user != request.user:
        return redirect("home")

    follow.status = "REJECTED"
    follow.save()

    return redirect("follow_requests")


@login_required
def unfollow(request, author_serial):
    actor = Author.objects.get(user=request.user)
    target = get_object_or_404(Author, serial=author_serial)

    Follow.objects.filter(actor=actor, target=target).delete()

    return redirect("home")



@login_required
def follow_requests_view(request):
    me = request.user.author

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
    me = request.user.author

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
    me = request.user.author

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
    actor = request.user.author
    target = get_object_or_404(Author, serial=author_serial)

    Follow.objects.filter(
        actor=actor,
        target=target,
        status="PENDING"
    ).delete()

    return redirect("authors:public_profile", author_serial=author_serial)


@login_required
def toggle_follow(request, author_serial):
    actor = request.user.author
    target = get_object_or_404(Author, serial=author_serial)

    follow = Follow.objects.filter(actor=actor, target=target).first()

    if follow:
        if follow.status == "ACCEPTED":
            follow.delete()
            return JsonResponse({"status": "NONE"})
        elif follow.status == "PENDING":
            follow.delete()
            return JsonResponse({"status": "NONE"})
    else:
        Follow.objects.create(actor=actor, target=target, status="PENDING")
        return JsonResponse({"status": "PENDING"})

    return JsonResponse({"status": "NONE"})
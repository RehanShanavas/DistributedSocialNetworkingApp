from django.urls import path
from .views import (
    approve_follow,
    cancel_request,
    follow_by_url,
    follow_requests_view,
    followers_view,
    following_view,
    friends_view,
    reject_follow,
    send_follow_request,
    toggle_follow,
    unfollow,
)

urlpatterns = [
    path("follow/<uuid:author_serial>/", send_follow_request, name="follow"),
    path("unfollow/<uuid:author_serial>/", unfollow, name="unfollow"),
    path("requests/", follow_requests_view, name="follow_requests"),
    path("approve/<uuid:follow_id>/", approve_follow, name="approve_follow"),
    path("reject/<uuid:follow_id>/", reject_follow, name="reject_follow"),
    path("cancel/<uuid:author_serial>/", cancel_request, name="cancel_follow"),
    path("followers/", followers_view, name="followers"),
    path("following/", following_view, name="following"),
    path("friends/", friends_view, name="friends"),
    path("toggle/<uuid:author_serial>/", toggle_follow, name="toggle_follow"),
    path("follow-by-url/", follow_by_url, name="follow_by_url"),
]
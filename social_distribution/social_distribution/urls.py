from authors.forms import LoginForm
from authors.views import search_view
from django.contrib import admin
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.urls import include, path
from drf_spectacular.views import (SpectacularAPIView, SpectacularRedocView,
                                   SpectacularSwaggerView)
from entries.views import (comment_like, entry_comment, entry_create,
                           entry_delete, entry_detail, entry_edit, entry_image,
                           entry_like, entry_list)
from social.views import (approve_follow, cancel_request, follow_by_url,
                          follow_requests_view, followers_view, following_view,
                          friends_view, reject_follow, send_follow_request,
                          toggle_follow, unfollow)


def home(request):
    return render(request, "main/home.html")

def add_entry(request):
    return render(request, "main/add_entry.html")

def profile(request):
    return redirect("authors:me")

def logout_view(request):
    auth_logout(request)
    return redirect("/accounts/login/")

class LoginAndVerifyView(LoginView):
    # Changes the condition for logging in to LoginForm's condition.
    # This allows checking if the Author is admin verified before logging in.
    authentication_form = LoginForm


urlpatterns = [
    path("admin/", admin.site.urls),
    path("authors/", include("authors.urls")),
    path("api/", include("api.urls")),
    path("nodes/", include("nodes.urls")),                          # ← new

    path("accounts/logout/", logout_view, name="logout"),
    path("accounts/login/", LoginAndVerifyView.as_view(), name="login"),
    path("accounts/", include("django.contrib.auth.urls")),

    path("", entry_list, name="home"),
    path("home/", entry_list, name="home"),
    path("search/", search_view, name="search"),
    path("add/", entry_create, name="add_entry"),
    path("profile/", profile, name="profile"),

    path("entries/<uuid:serial>/", entry_detail, name="entry_detail"),
    path("entries/<uuid:serial>/edit/", entry_edit, name="entry_edit"),
    path("entries/<uuid:serial>/delete/", entry_delete, name="entry_delete"),
    path("entries/<uuid:serial>/like/", entry_like, name="entry_like"),
    path("entries/<uuid:serial>/comment/", entry_comment, name="entry_comment"),

    path("social/", include(("social.urls", "social"), namespace="social")),

    path("follow/<uuid:author_serial>/", send_follow_request, name="follow"),
    path("unfollow/<uuid:author_serial>/", unfollow, name="unfollow"),
    path("social/follow-by-url/", follow_by_url, name="follow_by_url"),  # ← new
    path("social/toggle/<uuid:author_serial>/", toggle_follow, name="toggle_follow"),  # ← new

    path("requests/", follow_requests_view, name="follow_requests"),
    path("approve/<uuid:follow_id>/", approve_follow, name="approve_follow"),
    path("reject/<uuid:follow_id>/", reject_follow, name="reject_follow"),
    path("cancel/<uuid:author_serial>/", cancel_request, name="cancel_follow"),

    path("followers/", followers_view, name="followers"),
    path("following/", following_view, name="following"),
    path("friends/", friends_view, name="friends"),
    path("comments/<uuid:serial>/like/", comment_like, name="comment_like"),

    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
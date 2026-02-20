from django.contrib import admin
from django.contrib.auth import logout as auth_logout
from django.shortcuts import render, redirect
from django.urls import path, include
from authors.views import search_view

from entries.views import entry_create, entry_edit, entry_delete, entry_detail, entry_like, entry_comment

def home(request):
    return render(request, "main/home.html")

# def search(request):
#     return render(request, "main/search.html")

def add_entry(request):
    return render(request, "main/add_entry.html")

def profile(request):
    return redirect("authors:me")

def logout_view(request):
    auth_logout(request)
    return redirect("/accounts/login/")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("authors/", include("authors.urls")),
    path("accounts/logout/", logout_view, name="logout"),  
    path("accounts/", include("django.contrib.auth.urls")),
    path("", home, name="home"),
    path("home/", home, name="home"),
    path("search/", search_view, name="search"),
    path("add/", entry_create, name="add_entry"),
    path("profile/", profile, name="profile"),
    path("entries/<uuid:serial>/", entry_detail, name="entry_detail"),
    path("entries/<uuid:serial>/edit/", entry_edit, name="entry_edit"),
    path("entries/<uuid:serial>/delete/", entry_delete, name="entry_delete"),
    path("social/", include(("social.urls", "social"), namespace="social")),
    path("entries/<uuid:serial>/like/", entry_like, name="entry_like"),
    path("entries/<uuid:serial>/comment/", entry_comment, name="entry_comment"),
]

"""
URL configuration for social_distribution project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.shortcuts import render
from django.urls import path, include


# ---- Temporary layout-only views ----
def home(request):
    return render(request, "main/home.html")

def search(request):
    return render(request, "main/search.html")

def add_entry(request):
    return render(request, "main/add_entry.html")

def profile(request):
    return render(request, "main/profile.html")


urlpatterns = [
    # Admin
    path("admin/", admin.site.urls),

    # Auth (login, logout etc.)
    path("accounts/", include("django.contrib.auth.urls")),

    # Pages with left panel
    path("", home, name="home"),

    path("home/", home, name="home"),
    path("search/", search, name="search"),
    path("add/", add_entry, name="add_entry"),
    path("profile/", profile, name="profile"),
]

from django.urls import path
from . import views

app_name = "authors"

urlpatterns = [
    path("signup/", views.signup_view, name="signup"),
    path("me/", views.my_profile_redirect, name="me"),
    path("me/edit/", views.edit_profile_view, name="edit_profile"),
    path("<uuid:author_serial>/", views.public_profile_view, name="public_profile"),
    path("search/", views.search_view, name="search"),

]
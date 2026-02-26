from django.urls import path

from . import views

urlpatterns = [
    path("", views.entry_list, name="entry_list"),
    path("entries/create/", views.entry_create, name="entry_create"),
    path("entries/<uuid:serial>/edit/", views.entry_edit, name="entry_edit"),
    path("entries/<uuid:serial>/delete/", views.entry_delete, name="entry_delete"),
    path("entries/<uuid:serial>/", views.entry_detail, name="entry_detail"),
    path("entries/<uuid:serial>/image", views.entry_image, name="entry_image")
]

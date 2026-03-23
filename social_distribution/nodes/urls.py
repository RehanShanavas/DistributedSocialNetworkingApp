from django.urls import path

from . import views

app_name = "nodes"

urlpatterns = [
    path("", views.node_list, name="node_list"),
    path("add/", views.node_add, name="node_add"),
    path("<uuid:node_id>/edit/", views.node_edit, name="node_edit"),
    path("<uuid:node_id>/delete/", views.node_delete, name="node_delete"),
    path("<uuid:node_id>/toggle/", views.node_toggle, name="node_toggle"),
]
from django.urls import path

from . import views

app_name = "nodes"

urlpatterns = [
    # Main page
    path("", views.node_list, name="node_list"),

    # Outgoing nodes (RemoteNode)
    path("add/", views.node_add, name="node_add"),
    path("<uuid:node_id>/edit/", views.node_edit, name="node_edit"),
    path("<uuid:node_id>/delete/", views.node_delete, name="node_delete"),
    path("<uuid:node_id>/toggle/", views.node_toggle, name="node_toggle"),

    # Incoming credentials (InboxCredential)
    path("credentials/add/", views.credential_add, name="credential_add"),
    path("credentials/<uuid:cred_id>/edit/", views.credential_edit, name="credential_edit"),
    path("credentials/<uuid:cred_id>/delete/", views.credential_delete, name="credential_delete"),
    path("credentials/<uuid:cred_id>/toggle/", views.credential_toggle, name="credential_toggle"),
]
from django.contrib import admin

from .models import RemoteNode


@admin.register(RemoteNode)
class RemoteNodeAdmin(admin.ModelAdmin):
    """
    Admin interface for managing remote node connections.

    Admins can:
    - Add a new node by entering its URL, username, and password.
    - Disable a node instantly via the list toggle (no code changes needed).
    - Delete a node to permanently stop sharing with it.
    """

    list_display = ["url", "username", "is_enabled", "created"]
    list_editable = ["is_enabled"]
    search_fields = ["url", "username"]
    readonly_fields = ["id", "created"]

    fieldsets = [
        (
            "Connection",
            {
                "fields": ["url", "username", "password"],
                "description": (
                    "Enter the base URL of the remote node (must end with '/'). "
                    "These credentials are used for outgoing HTTP Basic Auth requests."
                ),
            },
        ),
        (
            "Status",
            {
                "fields": ["is_enabled"],
                "description": (
                    "Disable to block all incoming and outgoing communication "
                    "with this node without deleting it."
                ),
            },
        ),
        (
            "Metadata",
            {
                "fields": ["id", "created"],
                "classes": ["collapse"],
            },
        ),
    ]
    
from .models import InboxCredential, RemoteNode

@admin.register(InboxCredential)
class InboxCredentialAdmin(admin.ModelAdmin):
    list_display = ["username", "label", "is_enabled", "created"]
    list_editable = ["is_enabled"]
    search_fields = ["label", "username"]
    readonly_fields = ["id", "created"]
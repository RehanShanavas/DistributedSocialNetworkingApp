import uuid

from django.db import models


class RemoteNode(models.Model):
    """
    Represents a trusted remote node that this node can communicate with.

    Admins add nodes via the Django admin panel — no code changes required.
    Outgoing requests use (username, password) as HTTP Basic Auth credentials.
    Incoming requests from remote nodes are validated against this table.
    Disabling a node (is_enabled=False) blocks all in/outbound communication
    without deleting the record.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Base URL of the remote node, e.g. "https://node2.example.com/"
    # Must end with a trailing slash.
    url = models.URLField(unique=True)

    # Credentials this node sends when calling the remote node's API.
    username = models.CharField(max_length=100)
    password = models.CharField(max_length=100)

    # When False, all communication with this node is blocked.
    is_enabled = models.BooleanField(default=True)

    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["url"]

    def __str__(self):
        status = "enabled" if self.is_enabled else "disabled"
        return f"{self.url} ({status})"
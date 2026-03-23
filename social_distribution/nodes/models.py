import uuid

from django.db import models


class RemoteNode(models.Model):
    """
    A trusted remote node this node communicates with.

    Outgoing requests to this node use (username, password) as HTTP Basic Auth.
    Disabling blocks all in/outbound communication without deleting the record.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    url = models.URLField(unique=True)
    username = models.CharField(max_length=100)
    password = models.CharField(max_length=100)
    is_enabled = models.BooleanField(default=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["url"]

    def __str__(self):
        status = "enabled" if self.is_enabled else "disabled"
        return f"{self.url} ({status})"


class InboxCredential(models.Model):
    """
    Credentials that a remote node must present to POST to this node's inbox.

    Create one record per team/node you want to allow in.
    Disabling blocks that team's incoming requests without deleting the record.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    label = models.CharField(
        max_length=200,
        help_text="Name for this credential (e.g. 'Team Blue') to help you remember which node it belongs to.",
    )
    username = models.CharField(max_length=100, unique=True)
    password = models.CharField(max_length=100)
    is_enabled = models.BooleanField(default=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["label"]

    def __str__(self):
        return f"{self.label} ({self.username})"
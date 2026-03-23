import uuid

from django.contrib.auth.models import User
from django.db import models


class Author(models.Model):
    """
    Represents a user/author on this node, or a remote author known to this node.

    Key design decisions:
    - `serial` is the local UUID used in URL paths (e.g. /api/authors/<serial>/).
    - `fqid` is the globally unique full URL identifier (e.g. https://node1.example.com/api/authors/<serial>/).
      It must be set before the first save using create_author_fqid() from authors/services.py.
    - `is_remote` distinguishes local authors (users on this node) from remote
      authors that were discovered via federation.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE)

    serial = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    admin_verified = models.BooleanField(default=False)
    is_remote = models.BooleanField(default=False)

    display_name = models.CharField(max_length=200)
    github = models.URLField(blank=True)
    profile_image = models.URLField(blank=True)
    description = models.TextField(blank=True)

    # Full URL identifier — MUST be set via create_author_fqid() before saving.
    # No default is provided intentionally: a blank fqid means the author was
    # constructed incorrectly.  The signup_view and any federation code that
    # creates remote Author objects are responsible for populating this field.
    fqid = models.CharField(max_length=500, default="", unique=True)

    def __str__(self):
        return self.display_name

    def save(self, *args, **kwargs):
        # Guard: if fqid is still empty, raise rather than silently storing a
        # useless record.  This catches code paths that forget to call
        # create_author_fqid() before saving.
        if not self.fqid:
            raise ValueError(
                f"Author '{self.display_name}' must have a non-empty fqid before saving. "
                "Call create_author_fqid(request, author) first."
            )
        super().save(*args, **kwargs)
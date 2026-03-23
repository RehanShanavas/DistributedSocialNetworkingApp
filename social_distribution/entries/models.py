import uuid

from authors.models import Author
from django.db import models


class Entry(models.Model):
    VISIBILITY_CHOICES = [
        ("PUBLIC", "Public"),
        ("UNLISTED", "Unlisted"),
        ("FRIENDS", "Friends"),
        ("DELETED", "Deleted"),
    ]

    serial = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    author = models.ForeignKey(Author, on_delete=models.CASCADE)

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    content_type = models.CharField(max_length=50)
    content = models.TextField()

    visibility = models.CharField(
        max_length=10, choices=VISIBILITY_CHOICES, default="PUBLIC"
    )

    published = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    # Full URL used as the API-level identifier (FQID).
    # Set on first save using the author's own fqid as a prefix.
    fqid = models.CharField(default="")

    # Stores the GitHub event ID so we never duplicate GitHub-sourced entries.
    github_event_id = models.CharField(
        max_length=100, blank=True, default="", db_index=True
    )

    def save(self, *args, **kwargs):
        if not self.fqid:
            # author.fqid is expected to end with "/"
            self.fqid = f"{self.author.fqid}entries/{self.serial}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.author}: {self.title}"


class Like(models.Model):
    serial = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="likes")
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    published = models.DateTimeField(auto_now_add=True)

    fqid = models.CharField(default="")

    class Meta:
        unique_together = ("entry", "author")  # prevents duplicate likes

    def save(self, *args, **kwargs):
        if not self.fqid:
            # author.fqid is expected to end with "/"
            self.fqid = f"{self.author.fqid}liked/{self.serial}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"({self.entry}) liked by {self.author}"


class Comment(models.Model):
    serial = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    content = models.TextField()
    published = models.DateTimeField(auto_now_add=True)

    fqid = models.CharField(default="")

    class Meta:
        ordering = ["-published"]  # newest first by default

    def save(self, *args, **kwargs):
        if not self.fqid:
            # BUG FIX: author.fqid already ends with "/", so no extra slash needed.
            # Was: f"{self.author.fqid}/commented/{self.serial}"  ← double slash
            self.fqid = f"{self.author.fqid}commented/{self.serial}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Comment by {self.author} on {self.entry}"


class CommentLike(models.Model):
    serial = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    comment = models.ForeignKey(
        Comment, on_delete=models.CASCADE, related_name="likes"
    )
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    published = models.DateTimeField(auto_now_add=True)

    fqid = models.CharField(default="")
    object = models.CharField(default="")

    class Meta:
        unique_together = ("comment", "author")

    def save(self, *args, **kwargs):
        if not self.fqid:
            # author.fqid is expected to end with "/"
            self.fqid = f"{self.author.fqid}liked/{self.serial}"
        self.object = self.comment.fqid
        super().save(*args, **kwargs)

    def __str__(self):
        return f"({self.comment}) liked by {self.author}"
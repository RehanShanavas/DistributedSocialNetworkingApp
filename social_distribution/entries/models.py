import uuid

from authors.models import Author
from django.contrib.auth.models import User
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

    visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default="PUBLIC")

    published = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    @property
    def fqid(self):
        return f"http://localhost:8000/api/authors/{self.author.serial}/entries/{self.serial}"

    def __str__(self):
        return f"{self.author}: {self.title}"

class Like(models.Model):
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name='likes')
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    published = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('entry', 'author')  # prevents duplicate likes

    @property
    def fqid(self):
        return f"http://localhost:8000/api/authors/{self.author.serial}/liked/{self.id}"


class Comment(models.Model):
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    content = models.TextField()
    published = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-published']  # newest first by default

    @property
    def fqid(self):
        return f"http://localhost:8000/api/authors/{self.author.serial}/commented/{self.id}"

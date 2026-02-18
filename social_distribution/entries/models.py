from django.db import models
from authors.models import Author
import uuid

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

    def fqid(self):
        return f"http://localhost:8000/api/authors/{self.author.serial}/entries/{self.serial}"

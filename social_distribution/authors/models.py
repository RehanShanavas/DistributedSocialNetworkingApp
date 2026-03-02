import uuid

from django.contrib.auth.models import User
from django.db import models


class Author(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)

    serial = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    admin_verified = models.BooleanField(default=False)

    display_name = models.CharField(max_length=200)
    github = models.URLField(blank=True)
    profile_image = models.URLField(blank=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.display_name

    @property
    def fqid(self):
        return f"http://localhost:8000/api/authors/{self.serial}"



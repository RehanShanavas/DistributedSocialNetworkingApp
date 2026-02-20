from django.db import models
from django.contrib.auth.models import User
import uuid

class Author(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)

    serial = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)

    display_name = models.CharField(max_length=200)
    github = models.URLField(blank=True)
    profile_image = models.URLField(blank=True)
    description = models.TextField(blank=True)

    def fqid(self):
        return f"http://localhost:8000/api/authors/{self.serial}"



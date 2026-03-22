import uuid

from django.contrib.auth.models import User
from django.db import models


class Author(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    serial = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    admin_verified = models.BooleanField(default=False)
    is_remote = models.BooleanField(default=False)

    display_name = models.CharField(max_length=200)
    github = models.URLField(blank=True)
    profile_image = models.URLField(blank=True)
    description = models.TextField(blank=True)

    fqid = models.CharField(default="")

    def __str__(self):
        return self.display_name

    def save(self, *args, **kwargs):
        if not self.fqid:
            prefix = f"http://localhost:8000/api/authors/"
            self.fqid = prefix + str(self.serial)
        super(Author, self).save(*args, **kwargs)

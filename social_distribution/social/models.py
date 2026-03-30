import uuid

from authors.models import Author
from django.db import models


class Follow(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("ACCEPTED", "Accepted"),
        ("REJECTED", "Rejected"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    actor = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="following",   # authors I follow
    )

    target = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="followers",   # authors following me
    )

    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="PENDING")

    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("actor", "target")

    def __str__(self):
        return f"{self.actor} follow {self.target}"

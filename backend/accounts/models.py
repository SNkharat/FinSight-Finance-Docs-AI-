from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class FinSightUserManager(UserManager):
    """Superusers created with createsuperuser get the Admin role automatically."""

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", "admin")
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    """A FinSight user: Django's normal user + a role + a company."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        ACCOUNTANT = "accountant", "Accountant"
        VIEWER = "viewer", "Viewer"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.VIEWER)
    company = models.ForeignKey(
        "finance.Company",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
    )

    objects = FinSightUserManager()

    def __str__(self):
        return f"{self.username} ({self.role})"
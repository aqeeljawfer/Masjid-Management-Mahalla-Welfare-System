from django.contrib.auth.models import AbstractUser
from django.db import models


class UserRole(models.TextChoices):
    SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
    TREASURER = "TREASURER", "Treasurer"
    OFFICE_CLERK = "OFFICE_CLERK", "Office Clerk"


class User(AbstractUser):
    """Custom user model with strictly 3 RBAC roles (no Event Volunteer)."""

    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.OFFICE_CLERK,
        db_index=True,
    )
    phone = models.CharField(max_length=24, blank=True, default="")
    is_deleted = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_user"
        ordering = ["username"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role__in=["SUPER_ADMIN", "TREASURER", "OFFICE_CLERK"]),
                name="accounts_user_valid_role",
            )
        ]

    @property
    def is_super_admin(self) -> bool:
        return self.role == UserRole.SUPER_ADMIN or self.is_superuser

    @property
    def is_treasurer(self) -> bool:
        return self.role == UserRole.TREASURER

    @property
    def is_office_clerk(self) -> bool:
        return self.role == UserRole.OFFICE_CLERK

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"

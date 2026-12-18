from rest_framework.permissions import BasePermission

from apps.accounts.models import UserRole


class IsSuperAdmin(BasePermission):
    message = "Only SUPER_ADMIN may perform this action."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and not user.is_deleted
            and (user.role == UserRole.SUPER_ADMIN or user.is_superuser)
        )


class IsTreasurerOrAdmin(BasePermission):
    message = "Only TREASURER or SUPER_ADMIN may perform this action."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and not user.is_deleted
            and (
                user.role in (UserRole.SUPER_ADMIN, UserRole.TREASURER)
                or user.is_superuser
            )
        )


class IsClerkOrAbove(BasePermission):
    message = "Authentication with a valid MMWS role is required."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and not user.is_deleted
            and (
                user.role in (UserRole.SUPER_ADMIN, UserRole.TREASURER, UserRole.OFFICE_CLERK)
                or user.is_superuser
            )
        )

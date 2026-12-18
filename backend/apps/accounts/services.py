from django.db import transaction

from apps.accounts.models import User, UserRole
from apps.ops.services import log_audit


@transaction.atomic
def create_user(*, data: dict, actor=None, ip_address: str | None = None) -> User:
    password = data.pop("password")
    role = data.get("role", UserRole.OFFICE_CLERK)
    if role not in UserRole.values:
        raise ValueError(f"Invalid role: {role}")
    user = User(**data)
    user.set_password(password)
    if role == UserRole.SUPER_ADMIN:
        user.is_staff = True
    user.save()
    log_audit(
        user=actor,
        action="USER_CREATED",
        entity_type="User",
        entity_id=user.pk,
        new_value={"username": user.username, "role": user.role, "email": user.email},
        ip_address=ip_address,
    )
    return user


@transaction.atomic
def update_user(*, target: User, data: dict, actor=None, ip_address: str | None = None) -> User:
    old_val = {
        "email": target.email,
        "first_name": target.first_name,
        "last_name": target.last_name,
        "phone": target.phone,
        "role": target.role,
        "is_active": target.is_active,
    }
    password = data.pop("password", None)
    for field, value in data.items():
        setattr(target, field, value)
    if target.role == UserRole.SUPER_ADMIN:
        target.is_staff = True
    if password:
        target.set_password(password)
    target.save()
    log_audit(
        user=actor,
        action="USER_UPDATED",
        entity_type="User",
        entity_id=target.pk,
        old_value=old_val,
        new_value={
            "email": target.email,
            "first_name": target.first_name,
            "last_name": target.last_name,
            "phone": target.phone,
            "role": target.role,
            "is_active": target.is_active,
            "password_changed": bool(password),
        },
        ip_address=ip_address,
    )
    return target


@transaction.atomic
def deactivate_user(*, target: User, actor=None, ip_address: str | None = None) -> User:
    old_val = {"is_active": target.is_active, "is_deleted": target.is_deleted}
    target.is_active = False
    target.is_deleted = True
    target.save(update_fields=["is_active", "is_deleted", "updated_at"])
    log_audit(
        user=actor,
        action="USER_SOFT_DELETED",
        entity_type="User",
        entity_id=target.pk,
        old_value=old_val,
        new_value={"is_active": False, "is_deleted": True},
        ip_address=ip_address,
    )
    return target

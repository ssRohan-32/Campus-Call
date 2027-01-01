"""Server-side RBAC, role-integrity verification, and resource ownership checks."""
from __future__ import annotations

from ...errors import ForbiddenError
from .audit_service import record_security_event
from .integrity_service import verify_role_hmac


def assert_role_integrity(user_row: dict, ip_address: str | None = None):
    """Ensure ``users.role`` has not been tampered with directly in PostgreSQL."""
    stored_hmac = user_row.get("role_hmac")
    if not stored_hmac:
        # Unmigrated account fallback shouldn't happen once migration runs
        return
    key_ver = int(user_row.get("role_hmac_key_version") or 1)
    if not verify_role_hmac(user_row["id"], user_row["role"], stored_hmac, key_ver, ip_address=ip_address):
        raise ForbiddenError("Account role integrity verification failed. Access blocked and logged.")


def enforce_roles(user: dict, allowed_roles: tuple[str, ...], ip_address: str | None = None, resource: str = ""):
    if user["role"] not in allowed_roles:
        record_security_event(
            event_type="unauthorized_access",
            outcome="blocked",
            user_id=user.get("id"),
            severity="warning",
            ip_address=ip_address,
            metadata={"role": user["role"], "required": list(allowed_roles), "resource": resource},
        )
        raise ForbiddenError(f"Access denied. Required role: {', '.join(allowed_roles)}.")


def enforce_ownership_or_staff(user: dict, owner_id: int, ip_address: str | None = None, resource: str = ""):
    if user["role"] in {"moderator", "superadmin"}:
        return
    if int(user["id"]) != int(owner_id):
        record_security_event(
            event_type="unauthorized_access",
            outcome="blocked",
            user_id=user.get("id"),
            severity="warning",
            ip_address=ip_address,
            metadata={"reason": "ownership_mismatch", "resource": resource},
        )
        raise ForbiddenError("You do not have permission to access or modify another student's resource.")

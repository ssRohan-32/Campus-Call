"""Authentication & authorization decorators powered by custom ECDSA-P256 sessions,
database session revocation checks, CSRF protection, role HMAC verification, and
post-authorization decryption of user identity fields.
"""
from __future__ import annotations

from functools import wraps
import json
from flask import g, request

from .db import fetch_one
from .errors import ForbiddenError, UnauthorizedError
from .security.authentication.session_manager import extract_access_token, validate_active_session
from .security.services.access_control import assert_role_integrity, enforce_roles
from .security.services.secure_storage import load_encrypted_fields


def _decrypt_user_row(row: dict, actor_user_id: int | None = None, ip_address: str | None = None) -> dict:
    user = dict(row)
    if user.get("is_encrypted"):
        enc_u = load_encrypted_fields("users", user["id"], actor_user_id=actor_user_id, ip_address=ip_address)
        user["full_name"] = enc_u.get("full_name", "[Unavailable]")
        user["username"] = enc_u.get("username", "")
        user["email"] = enc_u.get("email", "")
        user["phone"] = enc_u.get("phone")
        user["avatar_url"] = enc_u.get("avatar_url")
    else:
        user["username"] = user.get("username") or (user.get("email", "").split("@")[0])

    if user.get("role") == "student" and user.get("sp_is_encrypted"):
        enc_sp = load_encrypted_fields("student_profiles", user["id"], actor_user_id=actor_user_id, ip_address=ip_address)
        user["student_id_number"] = enc_sp.get("student_id_number", "")
        user["bio"] = enc_sp.get("bio", "")
        if "department" in enc_sp:
            user["department"] = enc_sp["department"]
        if "program" in enc_sp:
            user["program"] = enc_sp["program"]
        if "semester" in enc_sp:
            user["semester"] = enc_sp["semester"]
        if "skills" in enc_sp:
            try:
                parsed_skills = json.loads(enc_sp["skills"])
                user["skills"] = parsed_skills if isinstance(parsed_skills, list) else []
            except (TypeError, ValueError):
                user["skills"] = []
    return user


def load_user_by_id(user_id: int, decrypt: bool = True, actor_user_id: int | None = None, ip_address: str | None = None):
    row = fetch_one(
        """
        SELECT
            u.id,
            u.full_name,
            u.username,
            u.email,
            u.status,
            u.phone,
            u.avatar_url,
            u.is_encrypted,
            u.last_login_at,
            u.created_at,
            r.name AS role,
            us.role_hmac,
            us.role_hmac_key_version,
            us.totp_enabled,
            us.recovery_codes_remaining,
            us.password_algo,
            us.password_iterations,
            sp.student_id_number,
            sp.department,
            sp.program,
            sp.semester,
            sp.bio,
            sp.skills,
            sp.points_balance,
            sp.lifetime_points_earned,
            sp.total_points_redeemed,
            sp.tasks_completed_count,
            sp.tasks_posted_count,
            sp.academic_integrity_agreed,
            sp.is_encrypted AS sp_is_encrypted
        FROM users u
        JOIN roles r ON r.id = u.role_id
        LEFT JOIN user_security us ON us.user_id = u.id
        LEFT JOIN student_profiles sp ON sp.user_id = u.id
        WHERE u.id = %s
        """,
        (user_id,),
    )
    if not row:
        return None
    if decrypt:
        return _decrypt_user_row(row, actor_user_id=actor_user_id or user_id, ip_address=ip_address)
    return dict(row)


def _authenticate_request(check_csrf: bool = True):
    token, from_cookie = extract_access_token()
    if not token:
        raise UnauthorizedError("Authentication required. Please log in.")
    ctx = validate_active_session(token, check_csrf=check_csrf, from_cookie=from_cookie)
    user_id = int(ctx["payload"]["sub"])

    # Load raw row first and verify role HMAC integrity BEFORE decrypting sensitive PII!
    raw_user = load_user_by_id(user_id, decrypt=False)
    if not raw_user:
        raise UnauthorizedError("Account no longer exists.")
    if raw_user["status"] != "active":
        raise ForbiddenError("Your account has been suspended. Please contact CampusCall administration.")
    assert_role_integrity(raw_user, ip_address=request.remote_addr)
    if not raw_user.get("totp_enabled") and not request.path.endswith("/logout"):
        raise ForbiddenError("Two-factor authentication enrollment is mandatory before accessing CampusCall.")

    # Authorization checks passed -> now decrypt sensitive user fields
    user = _decrypt_user_row(raw_user, actor_user_id=user_id, ip_address=request.remote_addr)
    g.current_user = user
    g.current_session = ctx["session"]
    g.current_token_header = ctx["header"]
    g.current_token_payload = ctx["payload"]
    return user


def get_optional_user():
    token, from_cookie = extract_access_token()
    if not token:
        return None
    try:
        ctx = validate_active_session(token, check_csrf=False, from_cookie=from_cookie)
        user_id = int(ctx["payload"]["sub"])
        raw_user = load_user_by_id(user_id, decrypt=False)
        if not raw_user or raw_user["status"] != "active" or not raw_user.get("totp_enabled"):
            return None
        assert_role_integrity(raw_user, ip_address=request.remote_addr)
        user = _decrypt_user_row(raw_user, actor_user_id=user_id, ip_address=request.remote_addr)
        g.current_user = user
        g.current_session = ctx["session"]
        return user
    except Exception:
        return None


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        _authenticate_request(check_csrf=True)
        return fn(*args, **kwargs)

    return wrapper


def require_roles(*allowed_roles: str):
    def decorator(fn):
        @wraps(fn)
        @require_auth
        def wrapper(*args, **kwargs):
            enforce_roles(g.current_user, allowed_roles, ip_address=request.remote_addr, resource=request.path)
            return fn(*args, **kwargs)

        return wrapper

    return decorator

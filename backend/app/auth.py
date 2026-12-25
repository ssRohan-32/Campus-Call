from datetime import datetime, timedelta, timezone
from functools import wraps

import bcrypt
import jwt
from flask import current_app, g, request

from .db import fetch_one
from .errors import ForbiddenError, UnauthorizedError


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), password_hash.encode("utf-8")
        )
    except ValueError:
        return False


def create_access_token(user_id: int, role: str, email: str) -> str:
    hours = current_app.config.get("JWT_EXPIRES_HOURS", 24)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=hours)).timestamp()),
    }
    return jwt.encode(payload, current_app.config["JWT_SECRET_KEY"], algorithm="HS256")


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            current_app.config["JWT_SECRET_KEY"],
            algorithms=["HS256"],
        )
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Your session has expired. Please log in again.")
    except jwt.InvalidTokenError:
        raise UnauthorizedError("Invalid authentication token.")


def _extract_token() -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    cookie_token = request.cookies.get("campuscall_token")
    if cookie_token:
        return cookie_token
    return None


def load_user_by_id(user_id: int):
    return fetch_one(
        """
        SELECT
            u.id,
            u.full_name,
            u.email,
            u.status,
            u.phone,
            u.avatar_url,
            u.last_login_at,
            u.created_at,
            r.name AS role,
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
            sp.academic_integrity_agreed
        FROM users u
        JOIN roles r ON r.id = u.role_id
        LEFT JOIN student_profiles sp ON sp.user_id = u.id
        WHERE u.id = %s
        """,
        (user_id,),
    )


def get_optional_user():
    token = _extract_token()
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        user = load_user_by_id(int(payload["sub"]))
        if user and user["status"] == "active":
            g.current_user = user
            return user
    except Exception:
        return None
    return None


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = _extract_token()
        if not token:
            raise UnauthorizedError("Authentication token is required.")
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
        user = load_user_by_id(user_id)
        if not user:
            raise UnauthorizedError("Account no longer exists.")
        if user["status"] != "active":
            raise ForbiddenError("Your account has been suspended. Please contact CampusCall support.")
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def require_roles(*allowed_roles: str):
    def decorator(fn):
        @wraps(fn)
        @require_auth
        def wrapper(*args, **kwargs):
            user = g.current_user
            if user["role"] not in allowed_roles:
                raise ForbiddenError(
                    f"Access denied. Required role: {', '.join(allowed_roles)}."
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator

"""Secure server-backed session management with HttpOnly cookies, CSRF protection,
ECDSA-P256 access tokens, and refresh-token rotation + replay detection.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from flask import Response, request

from ...config import Config
from ...db import execute, fetch_all, fetch_one, get_conn
from ...errors import ForbiddenError, UnauthorizedError
from ..crypto.hmac_sha256 import constant_time_compare
from ..services.audit_service import record_security_event
from .token_signing import sign_access_token, verify_access_token

ACCESS_COOKIE = "cc_access_token"
REFRESH_COOKIE = "cc_refresh_token"
CSRF_COOKIE = "cc_csrf_token"
CSRF_HEADER = "X-CSRF-Token"


def _hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_session(user: dict, ip_address: str | None = None, user_agent: str | None = None) -> dict:
    """Create a fresh DB session, sign ECDSA access token, hash refresh token, emit CSRF token."""
    session_id = f"sid_{secrets.token_hex(16)}"
    jti = secrets.token_hex(12)
    raw_refresh = secrets.token_urlsafe(48)
    refresh_hash = _hash_refresh_token(raw_refresh)
    csrf_token = secrets.token_hex(24)

    access_ttl = Config.ACCESS_TOKEN_TTL_SECONDS
    refresh_ttl = Config.REFRESH_TOKEN_TTL_SECONDS
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=refresh_ttl)

    with get_conn() as conn:
        access_token, sig_meta = sign_access_token(
            user_id=user["id"],
            role=user["role"],
            session_id=session_id,
            jti=jti,
            ttl_seconds=access_ttl,
            conn=conn,
        )
        execute(
            """
            INSERT INTO user_sessions (
                session_id, user_id, refresh_token_hash, csrf_token, access_jti,
                signing_key_id, signing_key_version, user_agent, ip_address, expires_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session_id,
                user["id"],
                refresh_hash,
                csrf_token,
                jti,
                sig_meta["key_id"],
                sig_meta["key_version"],
                (user_agent or "")[:255],
                (ip_address or "")[:64],
                expires_at,
            ),
            conn=conn,
        )
        record_security_event(
            event_type="session_created",
            outcome="success",
            user_id=user["id"],
            severity="info",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"session_id": session_id, "key_id": sig_meta["key_id"], "key_version": sig_meta["key_version"]},
            conn=conn,
        )

    return {
        "session_id": session_id,
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "csrf_token": csrf_token,
        "access_expires_at": sig_meta["exp"],
        "refresh_expires_at": expires_at.isoformat(),
    }


def attach_session_cookies(response: Response, session_bundle: dict):
    secure = Config.COOKIE_SECURE
    samesite = Config.COOKIE_SAMESITE
    response.set_cookie(
        ACCESS_COOKIE,
        session_bundle["access_token"],
        max_age=Config.ACCESS_TOKEN_TTL_SECONDS,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        session_bundle["refresh_token"],
        max_age=Config.REFRESH_TOKEN_TTL_SECONDS,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/api/auth",
    )
    # Readable by JS strictly for CSRF double-submit header; NEVER stores auth tokens
    response.set_cookie(
        CSRF_COOKIE,
        session_bundle["csrf_token"],
        max_age=Config.REFRESH_TOKEN_TTL_SECONDS,
        httponly=False,
        secure=secure,
        samesite=samesite,
        path="/",
    )
    return response


def clear_session_cookies(response: Response):
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/api/auth")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response


def extract_access_token() -> tuple[str | None, bool]:
    """Return ``(token, from_cookie)``. Prefers HttpOnly cookie over Bearer header."""
    cookie_tok = request.cookies.get(ACCESS_COOKIE)
    if cookie_tok:
        return cookie_tok, True
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        tok = auth_header[7:].strip()
        if tok:
            return tok, False
    return None, False


def validate_active_session(token: str, check_csrf: bool = False, from_cookie: bool = True) -> dict:
    """Verify ECDSA signature + active non-revoked DB session + optional CSRF double-submit."""
    header, payload = verify_access_token(token)
    session_id = payload.get("sid")
    if not session_id:
        raise UnauthorizedError("Token missing session identifier.")

    sess = fetch_one(
        "SELECT * FROM user_sessions WHERE session_id = %s",
        (session_id,),
    )
    if not sess or sess["is_revoked"]:
        raise UnauthorizedError("Session has been revoked. Please log in again.")
    if sess["expires_at"] <= datetime.now(timezone.utc):
        raise UnauthorizedError("Session expired. Please log in again.")
    if int(sess["user_id"]) != int(payload["sub"]):
        raise UnauthorizedError("Session user mismatch.")

    # Verify CSRF double-submit token on state-changing cookie-authenticated requests
    if check_csrf and from_cookie and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        csrf_hdr = request.headers.get(CSRF_HEADER, "")
        if not csrf_hdr or not constant_time_compare(csrf_hdr, sess["csrf_token"]):
            record_security_event(
                event_type="csrf_rejected",
                outcome="blocked",
                user_id=sess["user_id"],
                severity="warning",
                ip_address=request.remote_addr,
                metadata={"session_id": session_id, "path": request.path},
            )
            raise ForbiddenError("Invalid or missing CSRF token.")

    return {"header": header, "payload": payload, "session": sess}


def rotate_refresh_token(raw_refresh: str | None, ip_address: str | None = None, user_agent: str | None = None) -> dict:
    """Rotate refresh token atomically; detect token replay & revoke compromised session!"""
    if not raw_refresh:
        raise UnauthorizedError("Refresh token is missing.")
    token_hash = _hash_refresh_token(raw_refresh)

    with get_conn() as conn:
        sess = fetch_one(
            """
            SELECT s.*, r.name AS role
            FROM user_sessions s
            JOIN users u ON u.id = s.user_id
            JOIN roles r ON r.id = u.role_id
            WHERE s.refresh_token_hash = %s OR s.prev_refresh_token_hash = %s
            FOR UPDATE OF s
            """,
            (token_hash, token_hash),
            conn=conn,
        )
        if not sess:
            raise UnauthorizedError("Invalid refresh token.")

        # Replay detection: presenting an already-rotated previous refresh token revokes the entire session!
        if sess["prev_refresh_token_hash"] and constant_time_compare(token_hash, sess["prev_refresh_token_hash"]):
            execute(
                "UPDATE user_sessions SET is_revoked = TRUE, revoked_reason = 'refresh_replay_detected', revoked_at = NOW() WHERE id = %s",
                (sess["id"],),
                conn=conn,
            )
            record_security_event(
                event_type="refresh_token_replay_detected",
                outcome="blocked",
                user_id=sess["user_id"],
                severity="critical",
                ip_address=ip_address,
                metadata={"session_id": sess["session_id"]},
                conn=conn,
            )
            conn.commit()
            raise UnauthorizedError("Token reuse detected. Session revoked for security.")

        if sess["is_revoked"] or sess["expires_at"] <= datetime.now(timezone.utc):
            raise UnauthorizedError("Session is no longer active.")

        new_raw_refresh = secrets.token_urlsafe(48)
        new_refresh_hash = _hash_refresh_token(new_raw_refresh)
        new_jti = secrets.token_hex(12)
        new_csrf = secrets.token_hex(24)
        new_expires_at = datetime.now(timezone.utc) + timedelta(seconds=Config.REFRESH_TOKEN_TTL_SECONDS)

        access_token, sig_meta = sign_access_token(
            user_id=sess["user_id"],
            role=sess["role"],
            session_id=sess["session_id"],
            jti=new_jti,
            ttl_seconds=Config.ACCESS_TOKEN_TTL_SECONDS,
            conn=conn,
        )
        execute(
            """
            UPDATE user_sessions
            SET prev_refresh_token_hash = refresh_token_hash,
                refresh_token_hash = %s,
                access_jti = %s,
                csrf_token = %s,
                signing_key_id = %s,
                signing_key_version = %s,
                last_used_at = NOW(),
                expires_at = %s
            WHERE id = %s
            """,
            (
                new_refresh_hash, new_jti, new_csrf,
                sig_meta["key_id"], sig_meta["key_version"],
                new_expires_at, sess["id"],
            ),
            conn=conn,
        )
    return {
        "session_id": sess["session_id"],
        "user_id": sess["user_id"],
        "access_token": access_token,
        "refresh_token": new_raw_refresh,
        "csrf_token": new_csrf,
        "access_expires_at": sig_meta["exp"],
    }


def revoke_session(session_id: str, actor_user_id: int | None = None, reason: str = "user_logout", ip_address: str | None = None):
    execute(
        """
        UPDATE user_sessions
        SET is_revoked = TRUE, revoked_reason = %s, revoked_at = NOW()
        WHERE session_id = %s AND is_revoked = FALSE
        """,
        (reason, session_id),
    )
    record_security_event(
        event_type="session_revoked",
        outcome="success",
        user_id=actor_user_id,
        severity="info",
        ip_address=ip_address,
        metadata={"session_id": session_id, "reason": reason},
    )


def revoke_all_user_sessions(user_id: int, reason: str = "logout_all_devices", ip_address: str | None = None) -> int:
    cnt = execute(
        """
        UPDATE user_sessions
        SET is_revoked = TRUE, revoked_reason = %s, revoked_at = NOW()
        WHERE user_id = %s AND is_revoked = FALSE
        """,
        (reason, user_id),
    )
    record_security_event(
        event_type="session_revoked_all",
        outcome="success",
        user_id=user_id,
        severity="info",
        ip_address=ip_address,
        metadata={"revoked_count": int(cnt or 0), "reason": reason},
    )
    return int(cnt or 0)


def list_user_sessions(user_id: int, current_session_id: str | None = None) -> list[dict]:
    rows = fetch_all(
        """
        SELECT session_id, signing_key_id, signing_key_version, user_agent, ip_address,
               is_revoked, revoked_reason, created_at, last_used_at, expires_at
        FROM user_sessions
        WHERE user_id = %s AND is_revoked = FALSE AND expires_at > NOW()
        ORDER BY last_used_at DESC
        """,
        (user_id,),
    )
    return [
        {
            "session_id": r["session_id"],
            "is_current": r["session_id"] == current_session_id,
            "signing_key_id": r["signing_key_id"],
            "signing_key_version": int(r["signing_key_version"]),
            "user_agent": r["user_agent"] or "Unknown device",
            "ip_address": r["ip_address"] or "Unknown",
            "created_at": r["created_at"].isoformat(),
            "last_used_at": r["last_used_at"].isoformat(),
            "expires_at": r["expires_at"].isoformat(),
        }
        for r in rows
    ]

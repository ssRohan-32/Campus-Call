"""Authentication, 2FA, recovery codes, refresh rotation, and active session routes."""
from __future__ import annotations

from flask import Blueprint, g, jsonify, make_response, request

from ...auth import load_user_by_id, require_auth
from ...errors import ForbiddenError, UnauthorizedError
from ...services.auth_service import (
    change_password,
    confirm_totp_enrollment,
    confirm_totp_enrollment_challenge,
    disable_totp,
    login_step_one,
    login_step_two_verify,
    regenerate_recovery_codes,
    register_student,
    serialize_user,
    start_totp_enrollment,
    update_profile,
)
from ...validators import require_str
from ..authentication.session_manager import (
    REFRESH_COOKIE,
    attach_session_cookies,
    clear_session_cookies,
    list_user_sessions,
    revoke_all_user_sessions,
    revoke_session,
    rotate_refresh_token,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    result = register_student(
        data, ip_address=request.remote_addr, user_agent=request.headers.get("User-Agent")
    )
    # ZERO session cookies issued until mandatory TOTP OTP verification succeeds!
    return jsonify({**result, "message": "Account created. Scan the QR code and verify your 6-digit OTP to activate access."}), 201


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    result = login_step_one(
        data, ip_address=request.remote_addr, user_agent=request.headers.get("User-Agent")
    )
    # ZERO session cookies issued in Step 1 for any role (always requires 2FA login or enrollment!)
    return jsonify(result), 200


@auth_bp.post("/login/verify-2fa")
def login_verify_2fa():
    data = request.get_json(silent=True) or {}
    result = login_step_two_verify(
        data, ip_address=request.remote_addr, user_agent=request.headers.get("User-Agent")
    )
    resp = make_response(
        jsonify({"user": result["user"], "method": result["method"]}),
        200,
    )
    attach_session_cookies(resp, result["session"])
    return resp


@auth_bp.post("/refresh")
def refresh():
    raw_refresh = request.cookies.get(REFRESH_COOKIE)
    bundle = rotate_refresh_token(
        raw_refresh, ip_address=request.remote_addr, user_agent=request.headers.get("User-Agent")
    )
    user = load_user_by_id(bundle["user_id"])
    if not user or not user.get("totp_enabled"):
        raise ForbiddenError("Two-factor authentication enrollment is mandatory before refreshing a session.")
    resp = make_response(jsonify({"user": serialize_user(user), "refreshed": True}), 200)
    attach_session_cookies(resp, bundle)
    return resp


@auth_bp.post("/logout")
def logout():
    from ..authentication.session_manager import extract_access_token, validate_active_session
    tok, from_cookie = extract_access_token()
    if tok:
        try:
            ctx = validate_active_session(tok, check_csrf=False, from_cookie=from_cookie)
            revoke_session(
                ctx["session"]["session_id"],
                actor_user_id=ctx["session"]["user_id"],
                reason="user_logout",
                ip_address=request.remote_addr,
            )
        except Exception:
            pass
    resp = make_response(jsonify({"message": "Logged out successfully."}), 200)
    clear_session_cookies(resp)
    return resp


@auth_bp.post("/logout-all")
@require_auth
def logout_all():
    count = revoke_all_user_sessions(
        g.current_user["id"], reason="logout_all_devices", ip_address=request.remote_addr
    )
    resp = make_response(
        jsonify({"message": f"Logged out from {count} active session(s).", "revoked_count": count}),
        200,
    )
    clear_session_cookies(resp)
    return resp


@auth_bp.get("/sessions")
@require_auth
def sessions():
    cur_sid = g.current_session["session_id"] if getattr(g, "current_session", None) else None
    return jsonify({"items": list_user_sessions(g.current_user["id"], current_session_id=cur_sid)}), 200


@auth_bp.delete("/sessions/<session_id>")
@require_auth
def revoke_one_session(session_id: str):
    # Ownership check: users may only revoke their own session
    owned = [s["session_id"] for s in list_user_sessions(g.current_user["id"])]
    if session_id not in owned:
        raise UnauthorizedError("Session not found or does not belong to you.")
    revoke_session(session_id, actor_user_id=g.current_user["id"], reason="user_revoked_device", ip_address=request.remote_addr)
    resp = make_response(jsonify({"message": "Session revoked."}), 200)
    if getattr(g, "current_session", None) and g.current_session["session_id"] == session_id:
        clear_session_cookies(resp)
    return resp


@auth_bp.get("/me")
@require_auth
def me():
    return jsonify({"user": serialize_user(g.current_user)}), 200


@auth_bp.put("/profile")
@require_auth
def edit_profile():
    data = request.get_json(silent=True) or {}
    user = update_profile(g.current_user, data, ip_address=request.remote_addr)
    return jsonify({"user": user, "message": "Profile updated successfully."}), 200


@auth_bp.put("/password")
@require_auth
def edit_password():
    data = request.get_json(silent=True) or {}
    result = change_password(g.current_user, data, ip_address=request.remote_addr)
    resp = make_response(jsonify(result), 200)
    clear_session_cookies(resp)
    return resp


# ---------- 2FA Management (Mandatory Across All Roles) ----------
@auth_bp.post("/2fa/enroll")
@require_auth
def enroll_2fa():
    """Start authenticated authenticator re-binding (requires current password)."""
    data = request.get_json(silent=True) or {}
    pw = require_str(data, "current_password", "Current password", min_len=1) if g.current_user.get("totp_enabled") else None
    result = start_totp_enrollment(g.current_user, current_password=pw, ip_address=request.remote_addr)
    return jsonify(result), 200


@auth_bp.post("/2fa/verify-enrollment")
def verify_enroll_2fa():
    """Complete mandatory pre-auth 2FA enrollment (challenge_id + otp_code -> sets session cookies)
    OR authenticated authenticator re-binding (active session + otp_code).
    """
    data = request.get_json(silent=True) or {}
    otp = require_str(data, "otp_code", "6-digit OTP code", min_len=6, max_len=12)
    challenge_id = (data.get("challenge_id") or "").strip()

    if challenge_id:
        result = confirm_totp_enrollment_challenge(
            challenge_id,
            otp,
            ip_address=request.remote_addr,
            user_agent=request.headers.get("User-Agent"),
        )
        resp = make_response(
            jsonify(
                {
                    "user": result["user"],
                    "totp_enabled": True,
                    "recovery_codes": result["recovery_codes"],
                    "message": "Two-factor authentication enabled! Access granted.",
                }
            ),
            200,
        )
        attach_session_cookies(resp, result["session"])
        return resp

    # Authenticated re-bind path (user already logged in with mandatory 2FA)
    from ...auth import _authenticate_request
    user = _authenticate_request(check_csrf=True)
    result = confirm_totp_enrollment(user, otp, ip_address=request.remote_addr)
    return jsonify({**result, "message": "Authenticator app updated successfully!"}), 200


@auth_bp.post("/2fa/disable")
@require_auth
def disable_2fa():
    data = request.get_json(silent=True) or {}
    pw = str(data.get("current_password") or "")
    disable_totp(g.current_user, pw, ip_address=request.remote_addr)


@auth_bp.post("/2fa/recovery-codes/regenerate")
@require_auth
def regen_recovery_codes():
    data = request.get_json(silent=True) or {}
    pw = require_str(data, "current_password", "Current password", min_len=1)
    result = regenerate_recovery_codes(g.current_user, pw, ip_address=request.remote_addr)
    return jsonify({**result, "message": "New recovery codes generated. Save them safely."}), 200

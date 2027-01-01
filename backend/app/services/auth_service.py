"""Authentication service integrated with:
- Keyed HMAC-SHA256 blind indexes for username, email & student ID lookup
- Pure from-scratch RSA-OAEP-2048 encryption of PII before DB storage (zero symmetric encryption)
- Custom PBKDF2-HMAC-SHA256 password hashing (default 600,000 iterations)
- Role HMAC integrity tags
- Two-factor authentication (RFC 6238 TOTP) login challenges
- Custom ECDSA-P256 signed sessions with refresh rotation & HttpOnly cookies
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timedelta, timezone

from psycopg.types.json import Jsonb

from ..auth import load_user_by_id
from ..config import Config
from ..db import execute, execute_returning, fetch_one, get_conn
from ..errors import ConflictError, ForbiddenError, UnauthorizedError, ValidationError
from ..security.authentication.password_service import (
    hash_password_pbkdf2,
    validate_password_policy,
    verify_password_pbkdf2,
)
from ..security.authentication.session_manager import create_session, revoke_all_user_sessions
from ..security.authentication.two_factor import (
    MAX_TOTP_FAILURES,
    build_otpauth_uri,
    compute_lockout_time,
    consume_recovery_code,
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_qr_svg_data_uri,
    generate_recovery_codes,
    generate_totp_secret,
    is_totp_locked,
    verify_totp_code,
)
from ..security.services.access_control import assert_role_integrity
from ..security.services.audit_service import record_security_event
from ..security.services.integrity_service import compute_role_hmac
from ..security.services.secure_storage import (
    compute_blind_index,
    load_encrypted_fields,
    store_encrypted_fields,
)
from ..validators import (
    optional_str,
    parse_bool,
    require_str,
    validate_bracu_student_email,
    validate_email,
    validate_student_id,
)
from .notification_service import create_notification, get_bool_setting, get_int_setting, log_activity


def serialize_user(user: dict) -> dict:
    base = {
        "id": user["id"],
        "full_name": user["full_name"],
        "username": user.get("username") or "",
        "email": user["email"],
        "role": user["role"],
        "status": user["status"],
        "phone": user.get("phone"),
        "avatar_url": user.get("avatar_url"),
        "last_login_at": user["last_login_at"].isoformat() if user.get("last_login_at") else None,
        "created_at": user["created_at"].isoformat() if user.get("created_at") else None,
        "security": {
            "totp_enabled": bool(user.get("totp_enabled")),
            "recovery_codes_remaining": int(user.get("recovery_codes_remaining") or 0),
            "password_algo": user.get("password_algo") or "PBKDF2-HMAC-SHA256",
            "password_iterations": int(user.get("password_iterations") or Config.PBKDF2_ITERATIONS),
            "is_encrypted": bool(user.get("is_encrypted")),
        },
    }
    if user["role"] == "student":
        base["profile"] = {
            "student_id_number": user.get("student_id_number"),
            "department": user.get("department"),
            "program": user.get("program"),
            "semester": user.get("semester"),
            "bio": user.get("bio") or "",
            "skills": user.get("skills") or [],
            "points_balance": user.get("points_balance") or 0,
            "lifetime_points_earned": user.get("lifetime_points_earned") or 0,
            "total_points_redeemed": user.get("total_points_redeemed") or 0,
            "tasks_completed_count": user.get("tasks_completed_count") or 0,
            "tasks_posted_count": user.get("tasks_posted_count") or 0,
            "academic_integrity_agreed": bool(user.get("academic_integrity_agreed", True)),
        }
    return base


def _find_user_security_by_identifier(identifier: str):
    cleaned = identifier.strip().lower()
    bi_email = compute_blind_index("email", cleaned)
    bi_user = compute_blind_index("username", cleaned)
    return fetch_one(
        """
        SELECT
            u.id, u.status, u.is_encrypted, r.name AS role,
            us.password_salt, us.password_hash, us.password_iterations, us.password_algo,
            us.totp_enabled, us.totp_secret_enc, us.totp_pending_secret_enc,
            us.totp_last_timestep, us.totp_failed_attempts, us.totp_locked_until,
            us.recovery_codes_hashes, us.recovery_codes_remaining,
            us.role_hmac, us.role_hmac_key_version
        FROM user_security us
        JOIN users u ON u.id = us.user_id
        JOIN roles r ON r.id = u.role_id
        WHERE us.email_blind_index = %s OR us.username_blind_index = %s
        LIMIT 1
        """,
        (bi_email, bi_user),
    )


def register_student(data: dict, ip_address: str | None = None, user_agent: str | None = None):
    if not get_bool_setting("allow_new_registrations", True):
        raise ForbiddenError("New student registrations are temporarily paused.")

    full_name = require_str(data, "full_name", "Full name", min_len=2, max_len=120)
    email = validate_bracu_student_email(require_str(data, "email", "Email"))
    raw_username = optional_str(data, "username", 80) or email.split("@")[0]
    username = raw_username.strip().lower()
    if len(username) < 3:
        raise ValidationError("Username must be at least 3 characters.")

    password = validate_password_policy(require_str(data, "password", "Password", min_len=8, max_len=128))
    student_id_number = validate_student_id(require_str(data, "student_id_number", "Student ID"))
    department = optional_str(data, "department", 120) or "Computer Science & Engineering"
    program = optional_str(data, "program", 120) or "B.Sc. in CSE"
    semester = optional_str(data, "semester", 40) or "Spring 2026"
    phone = optional_str(data, "phone", 32)
    academic_integrity_agreed = parse_bool(data.get("academic_integrity_agreed"), False)

    if not academic_integrity_agreed:
        raise ValidationError(
            "You must agree to the BRAC University Academic Integrity Policy to join CampusCall."
        )

    email_bi = compute_blind_index("email", email)
    username_bi = compute_blind_index("username", username)
    sid_bi = compute_blind_index("student_id", student_id_number)
    pw_bundle = hash_password_pbkdf2(password, iterations=Config.PBKDF2_ITERATIONS)

    with get_conn() as conn:
        if fetch_one("SELECT user_id FROM user_security WHERE email_blind_index = %s", (email_bi,), conn=conn):
            raise ConflictError("An account with this BRAC University email already exists.")
        if fetch_one("SELECT user_id FROM user_security WHERE username_blind_index = %s", (username_bi,), conn=conn):
            raise ConflictError("This username is already taken.")
        if fetch_one("SELECT user_id FROM user_security WHERE student_id_blind_index = %s", (sid_bi,), conn=conn):
            raise ConflictError("This BRAC University Student ID is already registered.")

        role_row = fetch_one("SELECT id FROM roles WHERE name = 'student'", conn=conn)
        if not role_row:
            raise ValidationError("Student role is not configured in database.")

        welcome_bonus = get_int_setting("welcome_bonus_points", 0, conn=conn)

        # Insert placeholder values ONLY in plaintext columns (real PII goes into encrypted_records!)
        new_user = execute_returning(
            """
            INSERT INTO users (
                role_id, full_name, username, email, password_hash,
                status, phone, is_encrypted, last_login_at
            )
            VALUES (%s, '[ENCRYPTED]', '[ENCRYPTED]', %s, '[PBKDF2-SECURED]', 'active', NULL, TRUE, NOW())
            RETURNING id
            """,
            (role_row["id"], f"pending_{secrets.token_hex(6)}@encrypted.local"),
            conn=conn,
        )
        user_id = new_user["id"]
        execute("UPDATE users SET email = %s WHERE id = %s", (f"enc_{user_id}@encrypted.local", user_id), conn=conn)

        role_mac = compute_role_hmac(user_id, "student", 1)
        execute(
            """
            INSERT INTO user_security (
                user_id, username_blind_index, email_blind_index, student_id_blind_index,
                password_algo, password_salt, password_hash, password_iterations,
                role_hmac, role_hmac_key_version
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 1)
            """,
            (
                user_id, username_bi, email_bi, sid_bi,
                pw_bundle["password_algo"], pw_bundle["password_salt"],
                pw_bundle["password_hash"], pw_bundle["password_iterations"],
                role_mac,
            ),
            conn=conn,
        )

        # Pure asymmetric RSA-OAEP-2048 encryption of user identity (zero symmetric encryption)
        store_encrypted_fields(
            "users",
            user_id,
            {"full_name": full_name, "username": username, "email": email, "phone": phone},
            metadata={"role": "student"},
            conn=conn,
        )

        execute(
            """
            INSERT INTO student_profiles (
                user_id, student_id_number, department, program, semester, bio, skills,
                points_balance, lifetime_points_earned, academic_integrity_agreed, is_encrypted
            )
            VALUES (%s, %s, '[ENCRYPTED]', '[ENCRYPTED]', '[ENCRYPTED]', '', '{}'::text[], %s, %s, TRUE, TRUE)
            """,
            (user_id, f"ENC-{user_id}", welcome_bonus, welcome_bonus),
            conn=conn,
        )
        store_encrypted_fields(
            "student_profiles",
            user_id,
            {
                "student_id_number": student_id_number,
                "department": department,
                "program": program,
                "semester": semester,
                "bio": "",
                "skills": json.dumps([], separators=(",", ":")),
            },
            metadata={"user_id": user_id},
            conn=conn,
        )

        if welcome_bonus > 0:
            ref = f"BON-REG-{user_id}-{secrets.token_hex(3).upper()}"
            execute(
                """
                INSERT INTO points_transactions (
                    student_id, transaction_type, points_delta, balance_after,
                    description, reference_code
                )
                VALUES (%s, 'bonus', %s, %s, %s, %s)
                """,
                (user_id, welcome_bonus, welcome_bonus, "Welcome bonus points for joining CampusCall", ref),
                conn=conn,
            )

        create_notification(
            user_id,
            "Welcome to CampusCall!",
            "Your BRAC University student account is active and protected with pure asymmetric RSA-OAEP-2048 encryption."
            + (f" You received {welcome_bonus} welcome bonus points." if welcome_bonus > 0 else ""),
            "system",
            "/student/dashboard",
            conn=conn,
        )
        log_activity(
            user_id,
            "student",
            "user_registered",
            "user",
            user_id,
            f"New student account #{user_id} registered ({department}).",
            {"welcome_bonus": welcome_bonus},
            ip_address=ip_address,
            conn=conn,
        )
        record_security_event(
            event_type="user_registered",
            outcome="success",
            user_id=user_id,
            severity="info",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"password_algo": pw_bundle["password_algo"], "iterations": pw_bundle["password_iterations"]},
            conn=conn,
        )

        # Mandatory 2FA enrollment challenge — DO NOT create session or set cookies before OTP passes!
        totp_bundle = _prepare_pending_totp(user_id, email, conn=conn)
        challenge_id = _create_auth_challenge(
            user_id, "enroll_2fa", ttl_seconds=max(600, Config.LOGIN_CHALLENGE_TTL_SECONDS), conn=conn
        )
        record_security_event(
            event_type="totp_enrollment_challenge_issued",
            outcome="success",
            user_id=user_id,
            severity="info",
            ip_address=ip_address,
            user_agent=user_agent,
            conn=conn,
        )

    return {
        "requires_2fa_enrollment": True,
        "challenge_id": challenge_id,
        "expires_in": max(600, Config.LOGIN_CHALLENGE_TTL_SECONDS),
        **totp_bundle,
    }


def login_step_one(data: dict, ip_address: str | None = None, user_agent: str | None = None):
    identifier = require_str(data, "email", "Email or username", min_len=2, max_len=180)
    password = require_str(data, "password", "Password", min_len=1, max_len=128)

    sec_row = _find_user_security_by_identifier(identifier)
    if not sec_row:
        record_security_event(
            event_type="login_failed",
            outcome="failure",
            severity="warning",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"reason": "account_not_found"},
        )
        raise UnauthorizedError("Invalid email/username or password.")

    valid_pw = verify_password_pbkdf2(
        password,
        sec_row["password_salt"],
        sec_row["password_hash"],
        sec_row["password_iterations"],
    )
    if not valid_pw:
        record_security_event(
            event_type="login_failed",
            outcome="failure",
            user_id=sec_row["id"],
            severity="warning",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"reason": "invalid_password"},
        )
        raise UnauthorizedError("Invalid email/username or password.")

    if sec_row["status"] != "active":
        record_security_event(
            event_type="login_blocked",
            outcome="blocked",
            user_id=sec_row["id"],
            severity="warning",
            ip_address=ip_address,
            metadata={"reason": "account_suspended"},
        )
        raise ForbiddenError("Your account has been suspended. Please contact CampusCall administration.")

    # Verify user role HMAC BEFORE proceeding!
    assert_role_integrity(sec_row, ip_address=ip_address)

    # If 2FA is enabled, DO NOT issue any session token or cookie yet! Issue a login_2fa challenge.
    if sec_row["totp_enabled"]:
        challenge_id = _create_auth_challenge(sec_row["id"], "login_2fa", ttl_seconds=Config.LOGIN_CHALLENGE_TTL_SECONDS)
        record_security_event(
            event_type="login_2fa_challenge_issued",
            outcome="success",
            user_id=sec_row["id"],
            severity="info",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return {
            "requires_2fa": True,
            "requires_2fa_enrollment": False,
            "challenge_id": challenge_id,
            "expires_in": Config.LOGIN_CHALLENGE_TTL_SECONDS,
            "message": "Enter the 6-digit code from your authenticator app or a recovery code.",
        }

    # Mandatory 2FA: even unenrolled accounts (all roles) CANNOT get a session without verifying OTP first!
    enc_u = load_encrypted_fields("users", sec_row["id"], actor_user_id=sec_row["id"], ip_address=ip_address)
    email_label = enc_u.get("email") or identifier
    totp_bundle = _prepare_pending_totp(sec_row["id"], email_label)
    enroll_ttl = max(600, Config.LOGIN_CHALLENGE_TTL_SECONDS)
    challenge_id = _create_auth_challenge(sec_row["id"], "enroll_2fa", ttl_seconds=enroll_ttl)
    record_security_event(
        event_type="totp_enrollment_challenge_issued",
        outcome="success",
        user_id=sec_row["id"],
        severity="info",
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={"role": sec_row["role"], "source": "login"},
    )
    return {
        "requires_2fa": False,
        "requires_2fa_enrollment": True,
        "challenge_id": challenge_id,
        "expires_in": enroll_ttl,
        **totp_bundle,
        "message": "Two-factor authentication is mandatory. Scan the QR code and verify your first 6-digit OTP to finish signing in.",
    }


def login_step_two_verify(data: dict, ip_address: str | None = None, user_agent: str | None = None):
    challenge_id = require_str(data, "challenge_id", "Challenge ID", min_len=5, max_len=80)
    otp_code = optional_str(data, "otp_code", 16)
    recovery_code = optional_str(data, "recovery_code", 32)

    if not otp_code and not recovery_code:
        raise ValidationError("Enter either a 6-digit OTP code or a recovery code.")

    with get_conn() as conn:
        chl = fetch_one(
            "SELECT * FROM auth_challenges WHERE challenge_id = %s FOR UPDATE",
            (challenge_id,),
            conn=conn,
        )
        if not chl or chl["is_consumed"] or chl["purpose"] != "login_2fa":
            raise UnauthorizedError("Invalid or expired 2FA challenge.")
        if chl["expires_at"] <= datetime.now(timezone.utc):
            raise UnauthorizedError("2FA challenge expired. Please sign in again.")
        if int(chl["attempts"]) >= int(chl["max_attempts"]):
            raise ForbiddenError("Too many failed 2FA attempts. Please start a new login.")

        sec = fetch_one(
            """
            SELECT us.*, r.name AS role, u.status
            FROM user_security us
            JOIN users u ON u.id = us.user_id
            JOIN roles r ON r.id = u.role_id
            WHERE us.user_id = %s
            FOR UPDATE OF us
            """,
            (chl["user_id"],),
            conn=conn,
        )
        if not sec or sec["status"] != "active":
            raise ForbiddenError("Account unavailable.")
        if is_totp_locked(sec["totp_locked_until"]):
            raise ForbiddenError("2FA temporarily locked due to repeated failures. Try again later.")

        verified = False
        used_method = "totp"
        matched_step = None
        new_recovery_hashes = sec["recovery_codes_hashes"] or []

        if otp_code:
            secret_b32 = decrypt_totp_secret(sec["user_id"], sec["totp_secret_enc"], ip_address=ip_address, conn=conn)
            ok, matched_step, reason = verify_totp_code(
                secret_b32, otp_code, last_timestep=sec["totp_last_timestep"]
            )
            if ok:
                verified = True
            else:
                fails = int(sec["totp_failed_attempts"]) + 1
                lock_until = compute_lockout_time() if fails >= MAX_TOTP_FAILURES else None
                execute(
                    "UPDATE user_security SET totp_failed_attempts = %s, totp_locked_until = %s WHERE user_id = %s",
                    (fails, lock_until, sec["user_id"]),
                    conn=conn,
                )
                execute("UPDATE auth_challenges SET attempts = attempts + 1 WHERE id = %s", (chl["id"],), conn=conn)
                record_security_event(
                    event_type="totp_failed",
                    outcome="blocked" if reason == "replay_detected" else "failure",
                    user_id=sec["user_id"],
                    severity="warning",
                    ip_address=ip_address,
                    user_agent=user_agent,
                    metadata={"reason": reason, "attempts": fails},
                )
                conn.commit()
                if reason == "replay_detected":
                    raise UnauthorizedError("This OTP code has already been used (replay blocked). Wait for the next code.")
                raise UnauthorizedError("Invalid 6-digit authenticator code.")
        else:
            ok, remaining = consume_recovery_code(recovery_code, new_recovery_hashes)
            if ok:
                verified = True
                used_method = "recovery_code"
                new_recovery_hashes = remaining
            else:
                execute("UPDATE auth_challenges SET attempts = attempts + 1 WHERE id = %s", (chl["id"],), conn=conn)
                record_security_event(
                    event_type="totp_failed",
                    outcome="failure",
                    user_id=sec["user_id"],
                    severity="warning",
                    ip_address=ip_address,
                    user_agent=user_agent,
                    metadata={"reason": "invalid_recovery_code"},
                )
                conn.commit()
                raise UnauthorizedError("Invalid recovery code.")

        if verified:
            execute("UPDATE auth_challenges SET is_consumed = TRUE WHERE id = %s", (chl["id"],), conn=conn)
            execute(
                """
                UPDATE user_security
                SET totp_last_timestep = COALESCE(%s, totp_last_timestep),
                    totp_failed_attempts = 0,
                    totp_locked_until = NULL,
                    recovery_codes_hashes = %s,
                    recovery_codes_remaining = %s
                WHERE user_id = %s
                """,
                (matched_step, Jsonb(new_recovery_hashes), len(new_recovery_hashes), sec["user_id"]),
                conn=conn,
            )
            execute("UPDATE users SET last_login_at = NOW() WHERE id = %s", (sec["user_id"],), conn=conn)
            record_security_event(
                event_type="login_success",
                outcome="success",
                user_id=sec["user_id"],
                severity="info",
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={"role": sec["role"], "2fa": True, "method": used_method},
                conn=conn,
            )

    user = load_user_by_id(chl["user_id"])
    session_bundle = create_session(user, ip_address=ip_address, user_agent=user_agent)
    return {"user": serialize_user(user), "session": session_bundle, "method": used_method}


def _create_auth_challenge(user_id: int, purpose: str, ttl_seconds: int = 300, conn=None) -> str:
    challenge_id = f"chl_{secrets.token_hex(16)}"
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)
    execute(
        """
        INSERT INTO auth_challenges (challenge_id, user_id, purpose, expires_at)
        VALUES (%s, %s, %s, %s)
        """,
        (challenge_id, user_id, purpose, expires_at),
        conn=conn,
    )
    return challenge_id


def _prepare_pending_totp(user_id: int, email_label: str, conn=None) -> dict:
    secret_b32 = generate_totp_secret()
    enc_env = encrypt_totp_secret(user_id, "totp_pending_secret_enc", secret_b32, conn=conn)
    execute(
        "UPDATE user_security SET totp_pending_secret_enc = %s WHERE user_id = %s",
        (Jsonb(enc_env), user_id),
        conn=conn,
    )
    otpauth_uri = build_otpauth_uri(secret_b32, email_label)
    qr_svg_uri = generate_qr_svg_data_uri(otpauth_uri)
    return {
        "secret_manual_entry": secret_b32,
        "otpauth_uri": otpauth_uri,
        "qr_code_data_uri": qr_svg_uri,
    }


def start_totp_enrollment(user: dict, current_password: str | None = None, ip_address: str | None = None):
    # Re-binding an already-enabled authenticator requires password reauthentication.
    if user.get("totp_enabled"):
        if not current_password or not _verify_user_password(user["id"], current_password):
            record_security_event(
                event_type="totp_rebind_failed",
                outcome="failure",
                user_id=user["id"],
                severity="warning",
                ip_address=ip_address,
            )
            raise ValidationError("Incorrect password. Reauthentication is required to re-bind 2FA.")
    bundle = _prepare_pending_totp(user["id"], user["email"])
    record_security_event(
        event_type="totp_enrollment_started",
        outcome="success",
        user_id=user["id"],
        ip_address=ip_address,
    )
    return bundle


def confirm_totp_enrollment_challenge(
    challenge_id: str,
    otp_code: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
):
    """Pre-auth mandatory 2FA enrollment completion; issues session ONLY after valid OTP."""
    with get_conn() as conn:
        chl = fetch_one(
            "SELECT * FROM auth_challenges WHERE challenge_id = %s FOR UPDATE",
            (challenge_id,),
            conn=conn,
        )
        if not chl or chl["is_consumed"] or chl["purpose"] != "enroll_2fa":
            raise UnauthorizedError("Invalid or expired 2FA enrollment challenge.")
        if chl["expires_at"] <= datetime.now(timezone.utc):
            raise UnauthorizedError("2FA enrollment challenge expired. Please sign in again to restart setup.")
        if int(chl["attempts"]) >= int(chl["max_attempts"]):
            raise ForbiddenError("Too many failed OTP attempts. Please sign in again to restart setup.")

        sec = fetch_one(
            """
            SELECT us.*, r.name AS role, u.status
            FROM user_security us
            JOIN users u ON u.id = us.user_id
            JOIN roles r ON r.id = u.role_id
            WHERE us.user_id = %s
            FOR UPDATE OF us
            """,
            (chl["user_id"],),
            conn=conn,
        )
        if not sec or sec["status"] != "active":
            raise ForbiddenError("Account unavailable.")
        if not sec["totp_pending_secret_enc"]:
            raise ValidationError("No pending 2FA secret found. Please sign in again to restart setup.")

        secret_b32 = decrypt_totp_secret(sec["user_id"], sec["totp_pending_secret_enc"], ip_address=ip_address, conn=conn)
        ok, step, reason = verify_totp_code(secret_b32, otp_code)
        if not ok:
            execute("UPDATE auth_challenges SET attempts = attempts + 1 WHERE id = %s", (chl["id"],), conn=conn)
            record_security_event(
                event_type="totp_enrollment_failed",
                outcome="failure",
                user_id=sec["user_id"],
                severity="warning",
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={"reason": reason},
            )
            conn.commit()
            raise UnauthorizedError("Invalid 6-digit verification code. Check your authenticator clock and retry.")

        active_env = encrypt_totp_secret(sec["user_id"], "totp_secret_enc", secret_b32, conn=conn)
        plain_codes, hashed_codes = generate_recovery_codes()
        execute("UPDATE auth_challenges SET is_consumed = TRUE WHERE id = %s", (chl["id"],), conn=conn)
        execute(
            """
            UPDATE user_security
            SET totp_enabled = TRUE,
                totp_secret_enc = %s,
                totp_pending_secret_enc = NULL,
                totp_last_timestep = %s,
                totp_failed_attempts = 0,
                totp_locked_until = NULL,
                recovery_codes_hashes = %s,
                recovery_codes_remaining = %s
            WHERE user_id = %s
            """,
            (Jsonb(active_env), step, Jsonb(hashed_codes), len(hashed_codes), sec["user_id"]),
            conn=conn,
        )
        execute("UPDATE users SET last_login_at = NOW() WHERE id = %s", (sec["user_id"],), conn=conn)
        log_activity(
            sec["user_id"],
            sec["role"],
            "user_login",
            "user",
            sec["user_id"],
            f"User #{sec['user_id']} ({sec['role']}) completed mandatory 2FA enrollment and logged in.",
            {"role": sec["role"], "2fa": True},
            ip_address=ip_address,
            conn=conn,
        )
        record_security_event(
            event_type="totp_enabled",
            outcome="success",
            user_id=sec["user_id"],
            ip_address=ip_address,
            user_agent=user_agent,
            conn=conn,
        )
        record_security_event(
            event_type="login_success",
            outcome="success",
            user_id=sec["user_id"],
            severity="info",
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"role": sec["role"], "2fa": True, "method": "totp_enrollment"},
            conn=conn,
        )

    user = load_user_by_id(sec["user_id"])
    session_bundle = create_session(user, ip_address=ip_address, user_agent=user_agent)
    return {
        "user": serialize_user(user),
        "session": session_bundle,
        "totp_enabled": True,
        "recovery_codes": plain_codes,
    }


def confirm_totp_enrollment(user: dict, otp_code: str, ip_address: str | None = None):
    with get_conn() as conn:
        sec = fetch_one(
            "SELECT totp_pending_secret_enc FROM user_security WHERE user_id = %s FOR UPDATE",
            (user["id"],),
            conn=conn,
        )
        if not sec or not sec["totp_pending_secret_enc"]:
            raise ValidationError("No pending 2FA enrollment found. Start enrollment first.")

        secret_b32 = decrypt_totp_secret(user["id"], sec["totp_pending_secret_enc"], ip_address=ip_address, conn=conn)
        ok, step, reason = verify_totp_code(secret_b32, otp_code)
        if not ok:
            record_security_event(
                event_type="totp_enrollment_failed",
                outcome="failure",
                user_id=user["id"],
                severity="warning",
                ip_address=ip_address,
                metadata={"reason": reason},
            )
            raise ValidationError("Invalid 6-digit verification code. Check your authenticator clock and retry.")

        active_env = encrypt_totp_secret(user["id"], "totp_secret_enc", secret_b32, conn=conn)
        plain_codes, hashed_codes = generate_recovery_codes()
        execute(
            """
            UPDATE user_security
            SET totp_enabled = TRUE,
                totp_secret_enc = %s,
                totp_pending_secret_enc = NULL,
                totp_last_timestep = %s,
                totp_failed_attempts = 0,
                totp_locked_until = NULL,
                recovery_codes_hashes = %s,
                recovery_codes_remaining = %s
            WHERE user_id = %s
            """,
            (Jsonb(active_env), step, Jsonb(hashed_codes), len(hashed_codes), user["id"]),
            conn=conn,
        )
        record_security_event(
            event_type="totp_enabled",
            outcome="success",
            user_id=user["id"],
            ip_address=ip_address,
            conn=conn,
        )
    return {"totp_enabled": True, "recovery_codes": plain_codes}


def _verify_user_password(user_id: int, plain_password: str) -> bool:
    sec = fetch_one(
        "SELECT password_salt, password_hash, password_iterations FROM user_security WHERE user_id = %s",
        (user_id,),
    )
    if not sec:
        return False
    return verify_password_pbkdf2(
        plain_password, sec["password_salt"], sec["password_hash"], sec["password_iterations"]
    )


def disable_totp(user: dict, current_password: str, ip_address: str | None = None):
    record_security_event(
        event_type="totp_disable_blocked",
        outcome="blocked",
        user_id=user["id"],
        severity="warning",
        ip_address=ip_address,
        metadata={"reason": "mandatory_2fa_policy"},
    )
    raise ForbiddenError("Two-factor authentication is mandatory and cannot be disabled. Use authenticator re-binding to switch devices.")


def regenerate_recovery_codes(user: dict, current_password: str, ip_address: str | None = None):
    if not user.get("totp_enabled"):
        raise ValidationError("Enable 2FA before generating recovery codes.")
    if not _verify_user_password(user["id"], current_password):
        raise ValidationError("Incorrect password. Reauthentication required.")
    plain_codes, hashed_codes = generate_recovery_codes()
    execute(
        """
        UPDATE user_security
        SET recovery_codes_hashes = %s, recovery_codes_remaining = %s
        WHERE user_id = %s
        """,
        (Jsonb(hashed_codes), len(hashed_codes), user["id"]),
    )
    record_security_event(
        event_type="recovery_codes_regenerated",
        outcome="success",
        user_id=user["id"],
        ip_address=ip_address,
    )
    return {"recovery_codes": plain_codes}


def update_profile(user: dict, data: dict, ip_address: str | None = None):
    full_name = optional_str(data, "full_name", 120) or user["full_name"]
    if len(full_name) < 2:
        raise ValidationError("Full name must be at least 2 characters.")
    phone = optional_str(data, "phone", 32)
    avatar_url = optional_str(data, "avatar_url", 500)
    new_avatar = avatar_url if avatar_url is not None else user.get("avatar_url")

    with get_conn() as conn:
        execute(
            "UPDATE users SET avatar_url = CASE WHEN %s THEN '[ENCRYPTED]' ELSE NULL END WHERE id = %s",
            (bool(new_avatar), user["id"]),
            conn=conn,
        )
        store_encrypted_fields(
            "users",
            user["id"],
            {
                "full_name": full_name,
                "username": user.get("username") or user["email"].split("@")[0],
                "email": user["email"],
                "phone": phone,
                "avatar_url": new_avatar,
            },
            metadata={"role": user["role"]},
            conn=conn,
        )

        if user["role"] == "student":
            department = optional_str(data, "department", 120) or user.get("department") or "Computer Science & Engineering"
            program = optional_str(data, "program", 120) or user.get("program") or "B.Sc. in CSE"
            semester = optional_str(data, "semester", 40) or user.get("semester") or "Spring 2026"
            bio = str(data.get("bio") if data.get("bio") is not None else user.get("bio") or "").strip()[:1000]

            skills_raw = data.get("skills")
            if skills_raw is None:
                skills = user.get("skills") or []
            elif isinstance(skills_raw, list):
                skills = [str(s).strip()[:40] for s in skills_raw if str(s).strip()][:12]
            elif isinstance(skills_raw, str):
                skills = [s.strip()[:40] for s in skills_raw.split(",") if s.strip()][:12]
            else:
                raise ValidationError("Skills must be a list or comma-separated string.")

            execute(
                """
                UPDATE student_profiles
                SET student_id_number = %s, department = '[ENCRYPTED]', program = '[ENCRYPTED]',
                    semester = '[ENCRYPTED]', bio = '', skills = '{}'::text[], is_encrypted = TRUE
                WHERE user_id = %s
                """,
                (f"ENC-{user['id']}", user["id"]),
                conn=conn,
            )
            store_encrypted_fields(
                "student_profiles",
                user["id"],
                {
                    "student_id_number": user.get("student_id_number") or "",
                    "department": department,
                    "program": program,
                    "semester": semester,
                    "bio": bio,
                    "skills": json.dumps(skills, separators=(",", ":")),
                },
                metadata={"user_id": user["id"]},
                conn=conn,
            )

        log_activity(
            user["id"],
            user["role"],
            "profile_updated",
            "user",
            user["id"],
            f"User #{user['id']} updated profile details.",
            ip_address=ip_address,
            conn=conn,
        )

    updated = load_user_by_id(user["id"])
    return serialize_user(updated)


def change_password(user: dict, data: dict, ip_address: str | None = None):
    current_password = require_str(data, "current_password", "Current password", min_len=1)
    new_password = validate_password_policy(require_str(data, "new_password", "New password", min_len=8))

    if not _verify_user_password(user["id"], current_password):
        record_security_event(
            event_type="password_change_failed",
            outcome="failure",
            user_id=user["id"],
            severity="warning",
            ip_address=ip_address,
        )
        raise ValidationError("Current password is incorrect.")

    pw_bundle = hash_password_pbkdf2(new_password, iterations=Config.PBKDF2_ITERATIONS)
    with get_conn() as conn:
        execute(
            """
            UPDATE user_security
            SET password_algo = %s, password_salt = %s,
                password_hash = %s, password_iterations = %s
            WHERE user_id = %s
            """,
            (
                pw_bundle["password_algo"], pw_bundle["password_salt"],
                pw_bundle["password_hash"], pw_bundle["password_iterations"],
                user["id"],
            ),
            conn=conn,
        )
        log_activity(
            user["id"],
            user["role"],
            "password_changed",
            "user",
            user["id"],
            f"User #{user['id']} changed password (PBKDF2-HMAC-SHA256).",
            ip_address=ip_address,
            conn=conn,
        )
        record_security_event(
            event_type="password_changed",
            outcome="success",
            user_id=user["id"],
            ip_address=ip_address,
            metadata={"iterations": pw_bundle["password_iterations"]},
            conn=conn,
        )
    # Revoke other sessions upon password change for safety
    revoke_all_user_sessions(user["id"], reason="password_changed", ip_address=ip_address)
    return {"message": "Password updated successfully. Please log in again with your new password."}

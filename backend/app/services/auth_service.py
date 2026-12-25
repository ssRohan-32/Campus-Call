import secrets
from ..auth import create_access_token, hash_password, load_user_by_id, verify_password
from ..db import execute, execute_returning, fetch_one, get_conn
from ..errors import ConflictError, ForbiddenError, UnauthorizedError, ValidationError
from ..validators import (
    optional_str,
    parse_bool,
    require_str,
    validate_bracu_student_email,
    validate_email,
    validate_password,
    validate_student_id,
)
from .notification_service import create_notification, get_bool_setting, get_int_setting, log_activity


def serialize_user(user: dict) -> dict:
    base = {
        "id": user["id"],
        "full_name": user["full_name"],
        "email": user["email"],
        "role": user["role"],
        "status": user["status"],
        "phone": user.get("phone"),
        "avatar_url": user.get("avatar_url"),
        "last_login_at": user["last_login_at"].isoformat() if user.get("last_login_at") else None,
        "created_at": user["created_at"].isoformat() if user.get("created_at") else None,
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


def register_student(data: dict, ip_address: str | None = None):
    if not get_bool_setting("allow_new_registrations", True):
        raise ForbiddenError("New student registrations are temporarily paused.")

    full_name = require_str(data, "full_name", "Full name", min_len=2, max_len=120)
    email = validate_bracu_student_email(require_str(data, "email", "Email"))
    password = validate_password(require_str(data, "password", "Password", min_len=8, max_len=128))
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

    pw_hash = hash_password(password)

    with get_conn() as conn:
        existing_email = fetch_one(
            "SELECT id FROM users WHERE LOWER(email) = LOWER(%s)", (email,), conn=conn
        )
        if existing_email:
            raise ConflictError("An account with this BRAC University email already exists.")

        existing_sid = fetch_one(
            "SELECT user_id FROM student_profiles WHERE UPPER(student_id_number) = UPPER(%s)",
            (student_id_number,),
            conn=conn,
        )
        if existing_sid:
            raise ConflictError("This BRAC University Student ID is already registered.")

        role_row = fetch_one("SELECT id FROM roles WHERE name = 'student'", conn=conn)
        if not role_row:
            raise ValidationError("Student role is not configured in database.")

        welcome_bonus = get_int_setting("welcome_bonus_points", 0, conn=conn)

        new_user = execute_returning(
            """
            INSERT INTO users (role_id, full_name, email, password_hash, status, phone, last_login_at)
            VALUES (%s, %s, %s, %s, 'active', %s, NOW())
            RETURNING id
            """,
            (role_row["id"], full_name, email, pw_hash, phone),
            conn=conn,
        )
        user_id = new_user["id"]

        execute(
            """
            INSERT INTO student_profiles (
                user_id, student_id_number, department, program, semester,
                points_balance, lifetime_points_earned, academic_integrity_agreed
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
            """,
            (user_id, student_id_number, department, program, semester, welcome_bonus, welcome_bonus),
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
                (
                    user_id,
                    welcome_bonus,
                    welcome_bonus,
                    "Welcome bonus points for joining CampusCall",
                    ref,
                ),
                conn=conn,
            )

        create_notification(
            user_id,
            "Welcome to CampusCall!",
            (
                f"Your BRAC University student account is active."
                + (f" You received {welcome_bonus} welcome bonus points." if welcome_bonus > 0 else "")
            ),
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
            f"Student {full_name} ({student_id_number}) registered.",
            {"email": email, "department": department, "welcome_bonus": welcome_bonus},
            ip_address=ip_address,
            conn=conn,
        )

    user = load_user_by_id(user_id)
    token = create_access_token(user["id"], user["role"], user["email"])
    return {"token": token, "user": serialize_user(user)}


def login_user(data: dict, ip_address: str | None = None):
    email = validate_email(require_str(data, "email", "Email"))
    password = require_str(data, "password", "Password", min_len=1, max_len=128)

    row = fetch_one(
        """
        SELECT u.id, u.email, u.password_hash, u.status, u.full_name, r.name AS role
        FROM users u
        JOIN roles r ON r.id = u.role_id
        WHERE LOWER(u.email) = LOWER(%s)
        """,
        (email,),
    )
    if not row or not verify_password(password, row["password_hash"]):
        raise UnauthorizedError("Invalid email or password.")

    if row["status"] != "active":
        raise ForbiddenError("Your account has been suspended. Please contact CampusCall administration.")

    with get_conn() as conn:
        execute("UPDATE users SET last_login_at = NOW() WHERE id = %s", (row["id"],), conn=conn)
        log_activity(
            row["id"],
            row["role"],
            "user_login",
            "user",
            row["id"],
            f"{row['full_name']} logged in.",
            {"role": row["role"]},
            ip_address=ip_address,
            conn=conn,
        )

    user = load_user_by_id(row["id"])
    token = create_access_token(user["id"], user["role"], user["email"])
    return {"token": token, "user": serialize_user(user)}


def update_profile(user: dict, data: dict, ip_address: str | None = None):
    full_name = optional_str(data, "full_name", 120) or user["full_name"]
    if len(full_name) < 2:
        raise ValidationError("Full name must be at least 2 characters.")
    phone = optional_str(data, "phone", 32)
    avatar_url = optional_str(data, "avatar_url", 500)

    with get_conn() as conn:
        execute(
            """
            UPDATE users
            SET full_name = %s, phone = %s, avatar_url = COALESCE(%s, avatar_url)
            WHERE id = %s
            """,
            (full_name, phone, avatar_url, user["id"]),
            conn=conn,
        )

        if user["role"] == "student":
            department = optional_str(data, "department", 120) or user.get("department") or "Computer Science & Engineering"
            program = optional_str(data, "program", 120) or user.get("program") or "B.Sc. in CSE"
            semester = optional_str(data, "semester", 40) or user.get("semester") or "Spring 2026"
            bio = data.get("bio")
            if bio is None:
                bio = user.get("bio") or ""
            else:
                bio = str(bio).strip()[:1000]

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
                SET department = %s, program = %s, semester = %s, bio = %s, skills = %s
                WHERE user_id = %s
                """,
                (department, program, semester, bio, skills, user["id"]),
                conn=conn,
            )

        log_activity(
            user["id"],
            user["role"],
            "profile_updated",
            "user",
            user["id"],
            f"{full_name} updated profile details.",
            ip_address=ip_address,
            conn=conn,
        )

    updated = load_user_by_id(user["id"])
    return serialize_user(updated)


def change_password(user: dict, data: dict, ip_address: str | None = None):
    current_password = require_str(data, "current_password", "Current password", min_len=1)
    new_password = validate_password(require_str(data, "new_password", "New password", min_len=8))

    row = fetch_one("SELECT password_hash FROM users WHERE id = %s", (user["id"],))
    if not row or not verify_password(current_password, row["password_hash"]):
        raise ValidationError("Current password is incorrect.")

    new_hash = hash_password(new_password)
    with get_conn() as conn:
        execute("UPDATE users SET password_hash = %s WHERE id = %s", (new_hash, user["id"]), conn=conn)
        log_activity(
            user["id"],
            user["role"],
            "password_changed",
            "user",
            user["id"],
            f"{user['full_name']} changed account password.",
            ip_address=ip_address,
            conn=conn,
        )
    return {"message": "Password updated successfully."}

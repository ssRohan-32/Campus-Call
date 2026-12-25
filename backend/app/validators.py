import os
import re
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from werkzeug.utils import secure_filename

from .errors import ValidationError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
STUDENT_ID_RE = re.compile(r"^[A-Za-z0-9\-]{5,24}$")
SAFE_URL_RE = re.compile(r"^https?://", re.IGNORECASE)


def require_str(data: dict, field: str, label: str | None = None, min_len: int = 1, max_len: int = 5000) -> str:
    label = label or field.replace("_", " ").title()
    val = data.get(field)
    if val is None or not isinstance(val, str):
        raise ValidationError(f"{label} is required.")
    val = val.strip()
    if len(val) < min_len:
        raise ValidationError(f"{label} must be at least {min_len} character(s).")
    if len(val) > max_len:
        raise ValidationError(f"{label} must be at most {max_len} characters.")
    return val


def optional_str(data: dict, field: str, max_len: int = 5000) -> str | None:
    val = data.get(field)
    if val is None:
        return None
    if not isinstance(val, str):
        raise ValidationError(f"{field.replace('_', ' ').title()} must be text.")
    val = val.strip()
    if not val:
        return None
    if len(val) > max_len:
        raise ValidationError(f"{field.replace('_', ' ').title()} must be at most {max_len} characters.")
    return val


def validate_email(email: str) -> str:
    email = (email or "").strip().lower()
    if not EMAIL_RE.match(email) or len(email) > 180:
        raise ValidationError("Please provide a valid email address.")
    return email


def validate_bracu_student_email(email: str) -> str:
    email = validate_email(email)
    if not (email.endswith("@g.bracu.ac.bd") or email.endswith("@bracu.ac.bd")):
        raise ValidationError(
            "Registration is exclusively for BRAC University students (@g.bracu.ac.bd or @bracu.ac.bd)."
        )
    return email


def validate_student_id(student_id: str) -> str:
    sid = (student_id or "").strip().upper()
    if not STUDENT_ID_RE.match(sid):
        raise ValidationError("Student ID must be 5–24 alphanumeric characters (e.g., 22101045).")
    return sid


def validate_password(password: str, min_len: int = 8) -> str:
    if not isinstance(password, str) or len(password) < min_len:
        raise ValidationError(f"Password must be at least {min_len} characters long.")
    if len(password) > 128:
        raise ValidationError("Password is too long.")
    return password


def require_int(data: dict, field: str, label: str | None = None, min_val: int | None = None, max_val: int | None = None) -> int:
    label = label or field.replace("_", " ").title()
    val = data.get(field)
    if val is None or val == "":
        raise ValidationError(f"{label} is required.")
    try:
        num = int(val)
    except (TypeError, ValueError):
        raise ValidationError(f"{label} must be a whole number.")
    if min_val is not None and num < min_val:
        raise ValidationError(f"{label} must be at least {min_val}.")
    if max_val is not None and num > max_val:
        raise ValidationError(f"{label} must be at most {max_val}.")
    return num


def require_enum(data: dict, field: str, allowed: set[str], label: str | None = None) -> str:
    label = label or field.replace("_", " ").title()
    val = require_str(data, field, label, min_len=1, max_len=64).lower()
    if val not in allowed:
        raise ValidationError(f"{label} must be one of: {', '.join(sorted(allowed))}.")
    return val


def parse_bool(val, default: bool = False) -> bool:
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    if isinstance(val, str):
        return val.strip().lower() in {"true", "1", "yes", "on"}
    return default


def parse_datetime(val: str | None, field: str = "Deadline") -> datetime:
    if not val or not isinstance(val, str):
        raise ValidationError(f"{field} is required.")
    raw = val.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        raise ValidationError(f"{field} must be a valid ISO date/time.")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def parse_optional_date(val: str | None, field: str = "Date") -> date | None:
    if not val:
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    raw = str(val).strip()
    if not raw:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        raise ValidationError(f"{field} must be a valid YYYY-MM-DD date.")


def validate_optional_url(url: str | None, field: str = "URL") -> str | None:
    if not url:
        return None
    url = url.strip()
    if not url:
        return None
    if url.startswith("/api/uploads/") or url.startswith("/uploads/"):
        return url
    if not SAFE_URL_RE.match(url):
        raise ValidationError(f"{field} must start with http:// or https://.")
    if len(url) > 1000:
        raise ValidationError(f"{field} is too long.")
    return url


def parse_pagination(args, default_size: int = 12, max_size: int = 100) -> tuple[int, int, int]:
    try:
        page = max(1, int(args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        page_size = int(args.get("page_size", default_size))
    except (TypeError, ValueError):
        page_size = default_size
    page_size = max(1, min(page_size, max_size))
    offset = (page - 1) * page_size
    return page, page_size, offset


def save_uploaded_file(file_storage, upload_root: str, subdir: str, allowed_exts: set[str], max_mb: int = 5):
    if not file_storage or not file_storage.filename:
        return None
    original_name = secure_filename(file_storage.filename)
    if not original_name or "." not in original_name:
        raise ValidationError("Uploaded file must have a valid file extension.")
    ext = original_name.rsplit(".", 1)[1].lower()
    if ext not in allowed_exts:
        allowed_list = ", ".join(sorted(allowed_exts))
        raise ValidationError(f"File type '.{ext}' is not allowed. Allowed: {allowed_list}.")

    # Check stream size safely
    stream = file_storage.stream
    stream.seek(0, os.SEEK_END)
    size_bytes = stream.tell()
    stream.seek(0)
    if size_bytes == 0:
        raise ValidationError("Uploaded file is empty.")
    if size_bytes > max_mb * 1024 * 1024:
        raise ValidationError(f"File exceeds the maximum allowed size of {max_mb} MB.")

    target_dir = Path(upload_root) / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.{ext}"
    target_path = target_dir / stored_name
    file_storage.save(str(target_path))

    return {
        "url": f"/api/uploads/{subdir}/{stored_name}",
        "name": original_name[:255],
        "mime": (file_storage.mimetype or "application/octet-stream")[:120],
    }


def slugify(value: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9\s\-]", "", value.strip().lower())
    s = re.sub(r"[\s\-]+", "-", s).strip("-")
    return s or "category"

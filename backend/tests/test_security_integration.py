"""Integration tests covering DB encryption, blind indexes, 2FA, replay blocking,
HMAC tamper detection, role integrity, ECDSA sessions, refresh rotation, encrypted
file uploads, key rotation, and RBAC ownership enforcement against PostgreSQL.
"""
from __future__ import annotations

import io
import secrets
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.db import execute, fetch_all, fetch_one  # noqa: E402
from app.security.authentication.token_signing import sign_access_token  # noqa: E402
from app.security.authentication.two_factor import TOTP_PERIOD, compute_totp_code, decrypt_totp_secret  # noqa: E402
from app.security.key_management.key_rotation import rotate_key  # noqa: E402
from app.security.services.integrity_service import compute_role_hmac  # noqa: E402

DEMO_EMAILS_TO_RESTORE = [
    "admin@campuscall.bracu.ac.bd",
    "moderator@campuscall.bracu.ac.bd",
    "rafiq.ahmed@g.bracu.ac.bd",
    "nusrat.jahan@g.bracu.ac.bd",
]


@pytest.fixture(scope="module")
def app():
    application = create_app()
    application.config.update(TESTING=True)
    # Snapshot initial 2FA state for all demo users so tests leave DB cleanly ready for faculty QR demo
    orig_rows = fetch_all(
        """
        SELECT user_id, totp_enabled, totp_secret_enc, totp_pending_secret_enc,
               totp_last_timestep, totp_failed_attempts, totp_locked_until,
               recovery_codes_hashes, recovery_codes_remaining
        FROM user_security
        """
    )
    yield application
    from psycopg.types.json import Jsonb
    for r in orig_rows:
        execute(
            """
            UPDATE user_security
            SET totp_enabled = %s,
                totp_secret_enc = %s,
                totp_pending_secret_enc = %s,
                totp_last_timestep = %s,
                totp_failed_attempts = %s,
                totp_locked_until = %s,
                recovery_codes_hashes = %s,
                recovery_codes_remaining = %s
            WHERE user_id = %s
            """,
            (
                r["totp_enabled"],
                Jsonb(r["totp_secret_enc"]) if r["totp_secret_enc"] is not None else None,
                Jsonb(r["totp_pending_secret_enc"]) if r["totp_pending_secret_enc"] is not None else None,
                r["totp_last_timestep"],
                r["totp_failed_attempts"],
                r["totp_locked_until"],
                Jsonb(r["recovery_codes_hashes"] or []),
                r["recovery_codes_remaining"],
                r["user_id"],
            ),
        )


def get_cookie_val(client, name):
    ck = client.get_cookie(name)
    return ck.value if ck else None


def csrf_headers(client):
    tok = get_cookie_val(client, "cc_csrf_token")
    return {"X-CSRF-Token": tok} if tok else {}


def login_client(app, email, password):
    """Log in through the REAL mandatory 2FA flow (enroll or verify OTP) with zero bypass."""
    c = app.test_client()
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.get_json()
    body = r.get_json()
    # Step 1 MUST NEVER issue session cookies for any role!
    assert get_cookie_val(c, "cc_access_token") is None
    assert get_cookie_val(c, "cc_refresh_token") is None

    if body.get("requires_2fa_enrollment"):
        secret_b32 = body["secret_manual_entry"]
        otp = compute_totp_code(secret_b32, int(time.time() // TOTP_PERIOD))
        v = c.post(
            "/api/auth/2fa/verify-enrollment",
            json={"challenge_id": body["challenge_id"], "otp_code": otp},
        )
        assert v.status_code == 200, v.get_json()
        return c, v.get_json()

    assert body.get("requires_2fa") is True, body
    # Simulate waiting for next 30s TOTP window between automated test logins
    chl_row = fetch_one("SELECT user_id FROM auth_challenges WHERE challenge_id = %s", (body["challenge_id"],))
    sec_row = fetch_one("SELECT totp_secret_enc FROM user_security WHERE user_id = %s", (chl_row["user_id"],))
    execute("UPDATE user_security SET totp_last_timestep = NULL WHERE user_id = %s", (chl_row["user_id"],))
    secret_b32 = decrypt_totp_secret(chl_row["user_id"], sec_row["totp_secret_enc"])
    otp = compute_totp_code(secret_b32, int(time.time() // TOTP_PERIOD))
    v = c.post("/api/auth/login/verify-2fa", json={"challenge_id": body["challenge_id"], "otp_code": otp})
    assert v.status_code == 200, v.get_json()
    return c, v.get_json()


def test_database_stores_no_plaintext_pii(app):
    u = fetch_one("SELECT full_name, username, email, phone, avatar_url, is_encrypted FROM users LIMIT 1")
    assert u["is_encrypted"] is True
    assert u["full_name"] == "[ENCRYPTED]"
    assert u["username"] == "[ENCRYPTED]"
    assert u["email"].endswith("@encrypted.local")
    assert u["phone"] is None
    assert u["avatar_url"] in (None, "[ENCRYPTED]")

    sp = fetch_one("SELECT student_id_number, department, program, semester, skills, is_encrypted FROM student_profiles LIMIT 1")
    assert sp["is_encrypted"] is True
    assert sp["student_id_number"].startswith("ENC-")
    assert sp["department"] == "[ENCRYPTED]"
    assert sp["program"] == "[ENCRYPTED]"
    assert sp["semester"] == "[ENCRYPTED]"
    assert sp["skills"] == []

    t = fetch_one("SELECT title, description, location_details, attachment_name, is_encrypted FROM tasks LIMIT 1")
    assert t["is_encrypted"] is True
    assert t["title"] == "[ENCRYPTED]"
    assert t["description"] == "[ENCRYPTED]"
    assert t["location_details"] == "[ENCRYPTED]"
    assert t["attachment_name"] in (None, "[ENCRYPTED]")

    bad_ma = fetch_one("SELECT COUNT(*) AS cnt FROM moderation_actions WHERE is_encrypted = FALSE OR reason <> '[ENCRYPTED]'")["cnt"]
    assert bad_ma == 0
    bad_tr = fetch_one("SELECT COUNT(*) AS cnt FROM task_reports WHERE is_encrypted = FALSE OR description <> '[ENCRYPTED]' OR (resolution_notes IS NOT NULL AND resolution_notes <> '[ENCRYPTED]')")["cnt"]
    assert bad_tr == 0
    bad_att = fetch_one("SELECT COUNT(*) AS cnt FROM tasks WHERE attachment_name IS NOT NULL AND attachment_name <> '[ENCRYPTED]'")["cnt"]
    assert bad_att == 0
    bad_ev = fetch_one("SELECT COUNT(*) AS cnt FROM task_submissions WHERE evidence_name IS NOT NULL AND evidence_name <> '[ENCRYPTED]'")["cnt"]
    assert bad_ev == 0

    # Blind indexes exist and are 64-hex HMAC-SHA256 digests
    us = fetch_one("SELECT email_blind_index, password_algo, password_iterations FROM user_security LIMIT 1")
    assert len(us["email_blind_index"]) == 64
    assert us["password_algo"] == "PBKDF2-HMAC-SHA256"
    assert us["password_iterations"] == 600000

    # Strictly pure asymmetric encryption in PostgreSQL (ZERO AES-256-GCM rows)
    sym_cnt = fetch_one("SELECT COUNT(*) AS cnt FROM encrypted_records WHERE algorithm NOT IN ('RSA-OAEP-2048', 'ECC-ELGAMAL-P256') OR wrapped_dek_b64 <> 'DIRECT-ASYMMETRIC' OR nonce_b64 <> 'ASYM'")["cnt"]
    assert sym_cnt == 0
    bad_keys = fetch_one("SELECT COUNT(*) AS cnt FROM crypto_keys WHERE priv_nonce <> 'RSA-OAEP-2048-KEK' OR priv_tag <> 'OAEP-SHA256'")["cnt"]
    assert bad_keys == 0

    # Public key distribution endpoint exposes active public keys ONLY (never private keys)
    pk_res = app.test_client().get("/api/security/keys/public")
    assert pk_res.status_code == 200
    items = pk_res.get_json()["items"]
    assert {i["purpose"] for i in items} == {"rsa_encryption", "ecc_encryption", "ecc_signing"}
    for item in items:
        assert "encrypted_private_key" not in item
        assert "priv_hmac" not in item
        assert "d" not in (item.get("public_key") or {})
        assert "p" not in (item.get("public_key") or {})
        assert "q" not in (item.get("public_key") or {})


def test_2fa_enrollment_login_replay_and_recovery_codes(app):
    suf = secrets.token_hex(3)
    email = f"sec2fa.{suf}@g.bracu.ac.bd"
    sid = f"2510{suf[:4].upper()}"
    c = app.test_client()

    reg = c.post(
        "/api/auth/register",
        json={
            "full_name": "TwoFactor Student",
            "email": email,
            "student_id_number": sid,
            "password": "StrongPassword@1",
            "academic_integrity_agreed": True,
        },
    )
    assert reg.status_code == 201, reg.get_json()
    reg_body = reg.get_json()
    assert reg_body["requires_2fa_enrollment"] is True
    assert reg_body["qr_code_data_uri"].startswith("data:image/svg+xml;base64,")
    secret_b32 = reg_body["secret_manual_entry"]
    enroll_chl = reg_body["challenge_id"]

    # CRITICAL: ZERO session cookies and NO dashboard access before OTP verification!
    assert get_cookie_val(c, "cc_access_token") is None
    assert get_cookie_val(c, "cc_refresh_token") is None
    assert c.get("/api/auth/me").status_code == 401
    assert c.get("/api/users/dashboard").status_code == 401
    assert c.get("/api/tasks").status_code == 401

    uid = fetch_one("SELECT user_id FROM auth_challenges WHERE challenge_id = %s", (enroll_chl,))["user_id"]

    try:
        # Logging in again BEFORE completing enrollment MUST still force enrollment & issue ZERO cookies!
        c_pre = app.test_client()
        pre_login = c_pre.post("/api/auth/login", json={"email": email, "password": "StrongPassword@1"})
        assert pre_login.status_code == 200
        assert pre_login.get_json()["requires_2fa_enrollment"] is True
        assert get_cookie_val(c_pre, "cc_access_token") is None
        fresh_secret = pre_login.get_json()["secret_manual_entry"]
        fresh_chl = pre_login.get_json()["challenge_id"]

        # Verify mandatory enrollment with live OTP -> ONLY NOW session cookies are issued!
        cur_step = int(time.time() // TOTP_PERIOD)
        otp_now = compute_totp_code(fresh_secret, cur_step)
        ver_enr = c_pre.post(
            "/api/auth/2fa/verify-enrollment",
            json={"challenge_id": fresh_chl, "otp_code": otp_now},
        )
        assert ver_enr.status_code == 200, ver_enr.get_json()
        assert get_cookie_val(c_pre, "cc_access_token") is not None
        assert c_pre.get("/api/auth/me").status_code == 200
        recovery_codes = ver_enr.get_json()["recovery_codes"]
        assert len(recovery_codes) == 8

        # Disabling mandatory 2FA MUST be blocked (403 Forbidden)!
        dis = c_pre.post(
            "/api/auth/2fa/disable",
            json={"current_password": "StrongPassword@1"},
            headers=csrf_headers(c_pre),
        )
        assert dis.status_code == 403

        # Stale cookie for an unenrolled user MUST also be blocked (403 Forbidden)!
        execute("UPDATE user_security SET totp_enabled = FALSE WHERE user_id = %s", (uid,))
        assert c_pre.get("/api/auth/me").status_code == 403
        assert c_pre.post("/api/auth/refresh").status_code == 403
        execute("UPDATE user_security SET totp_enabled = TRUE WHERE user_id = %s", (uid,))

        # Logout
        c_pre.post("/api/auth/logout", headers=csrf_headers(c_pre))

        # Login step 1 returns challenge and MUST NOT set access cookie
        c2 = app.test_client()
        s1 = c2.post("/api/auth/login", json={"email": email, "password": "StrongPassword@1"})
        assert s1.status_code == 200
        assert s1.get_json()["requires_2fa"] is True
        chl_id = s1.get_json()["challenge_id"]
        assert get_cookie_val(c2, "cc_access_token") is None

        # Replay of the SAME OTP timestep used during enrollment MUST be blocked!
        replay = c2.post("/api/auth/login/verify-2fa", json={"challenge_id": chl_id, "otp_code": otp_now})
        assert replay.status_code == 401

        # Next valid OTP timestep succeeds (+1 drift step allowed)
        next_otp = compute_totp_code(fresh_secret, cur_step + 1)
        ok2 = c2.post("/api/auth/login/verify-2fa", json={"challenge_id": chl_id, "otp_code": next_otp})
        assert ok2.status_code == 200, ok2.get_json()
        assert get_cookie_val(c2, "cc_access_token") is not None

        # Logout and test single-use recovery code
        c2.post("/api/auth/logout", headers=csrf_headers(c2))
        s1b = c2.post("/api/auth/login", json={"email": email, "password": "StrongPassword@1"})
        chl2 = s1b.get_json()["challenge_id"]
        rc_ok = c2.post("/api/auth/login/verify-2fa", json={"challenge_id": chl2, "recovery_code": recovery_codes[0]})
        assert rc_ok.status_code == 200

        # Reusing consumed recovery code MUST fail
        c2.post("/api/auth/logout", headers=csrf_headers(c2))
        s1c = c2.post("/api/auth/login", json={"email": email, "password": "StrongPassword@1"})
        chl3 = s1c.get_json()["challenge_id"]
        rc_reuse = c2.post("/api/auth/login/verify-2fa", json={"challenge_id": chl3, "recovery_code": recovery_codes[0]})
        assert rc_reuse.status_code == 401
    finally:
        execute("DELETE FROM points_transactions WHERE student_id = %s", (uid,))
        execute("DELETE FROM activity_logs WHERE actor_id = %s", (uid,))
        execute("DELETE FROM encrypted_records WHERE entity_type IN ('users','student_profiles') AND entity_id = %s", (str(uid),))
        execute("DELETE FROM users WHERE id = %s", (uid,))


def test_session_signature_refresh_rotation_and_revocation(app):
    c, _ = login_client(app, "rafiq.ahmed@g.bracu.ac.bd", "Student@123")
    assert c.get("/api/auth/me").status_code == 200

    # Tampered ECDSA token must be rejected
    bad_tok_client = app.test_client()
    r = bad_tok_client.get("/api/auth/me", headers={"Authorization": "Bearer aaa.bbb.ccc"})
    assert r.status_code == 401

    # Grab initial refresh cookie before rotating (path=/api/auth!)
    ck_ref = c.get_cookie("cc_refresh_token", path="/api/auth")
    assert ck_ref is not None
    old_refresh = ck_ref.value

    # Rotate refresh token
    rot = c.post("/api/auth/refresh")
    assert rot.status_code == 200
    assert rot.get_json()["refreshed"] is True

    # Replaying the OLD rotated refresh token revokes the entire session!
    replay_client = app.test_client()
    replay_client.set_cookie("cc_refresh_token", old_refresh, path="/api/auth")
    rep_res = replay_client.post("/api/auth/refresh")
    assert rep_res.status_code == 401

    # Original session is now revoked too!
    assert c.get("/api/auth/me").status_code == 401


def test_hmac_tamper_detection_and_role_integrity(app):
    adm_c, _ = login_client(app, "admin@campuscall.bracu.ac.bd", "Admin@1234")
    demo = adm_c.post("/api/security/demo/hmac-tamper", headers=csrf_headers(adm_c))
    assert demo.status_code == 200
    assert demo.get_json()["original_verified"] is True
    assert demo.get_json()["tamper_detected"] is True

    # Direct DB role tampering MUST be blocked and detected!
    stu = fetch_one(
        "SELECT u.id, r.name AS role FROM users u JOIN roles r ON r.id = u.role_id WHERE r.name = 'student' LIMIT 1"
    )
    stu_c, _ = login_client(app, "nusrat.jahan@g.bracu.ac.bd", "Student@123")
    nusrat = fetch_one(
        "SELECT u.id, u.role_id FROM users u JOIN user_security us ON us.user_id = u.id WHERE us.user_id = %s",
        (stu_c.get("/api/auth/me").get_json()["user"]["id"],),
    )
    admin_role_id = fetch_one("SELECT id FROM roles WHERE name = 'superadmin'")["id"]
    try:
        # Simulate attacker escalating role directly in PostgreSQL
        execute("UPDATE users SET role_id = %s WHERE id = %s", (admin_role_id, nusrat["id"]))
        blocked = stu_c.get("/api/admin/dashboard")
        assert blocked.status_code == 403
    finally:
        execute("UPDATE users SET role_id = %s WHERE id = %s", (nusrat["role_id"], nusrat["id"]))


def test_ownership_rbac_and_encrypted_file_upload(app):
    rafiq_c, _ = login_client(app, "rafiq.ahmed@g.bracu.ac.bd", "Student@123")
    nusrat_c, _ = login_client(app, "nusrat.jahan@g.bracu.ac.bd", "Student@123")

    cat = fetch_one("SELECT id FROM task_categories WHERE slug = 'campus-assistance'")
    deadline = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    res = rafiq_c.post(
        "/api/tasks",
        headers=csrf_headers(rafiq_c),
        data={
            "title": "Encrypted Attachment Ownership Test",
            "description": "Testing that uploaded files are encrypted on disk and only authorized users can download them.",
            "category_id": str(cat["id"]),
            "reward_points": "60",
            "deadline": deadline,
            "location_type": "campus",
            "location_details": "Library Desk",
            "attachment": (io.BytesIO(b"secret campus task PDF bytes"), "campus_note.txt"),
        },
        content_type="multipart/form-data",
    )
    assert res.status_code == 201, res.get_json()
    task = res.get_json()["task"]
    file_url = task["attachment_url"]
    file_id = file_url.rsplit("/", 1)[-1]

    try:
        # Verify attachment_name column in tasks is scrubbed (encrypted via ECC ElGamal!)
        raw_task = fetch_one("SELECT attachment_name FROM tasks WHERE id = %s", (task["id"],))
        assert raw_task["attachment_name"] == "[ENCRYPTED]"
        assert task["attachment_name"] == "campus_note.txt"

        # Verify on-disk file is ciphertext (does NOT contain plaintext!)
        ef = fetch_one("SELECT storage_path, wrap_algorithm, wrapped_dek_b64, nonce_b64 FROM encrypted_files WHERE file_id = %s", (file_id,))
        assert ef["wrap_algorithm"] == "RSA-OAEP-2048"
        assert ef["wrapped_dek_b64"] == "DIRECT-ASYMMETRIC"
        assert ef["nonce_b64"] == "ASYM"
        raw_disk = Path(ef["storage_path"]).read_bytes()
        assert raw_disk.startswith(b"RSAO")
        assert b"secret campus task" not in raw_disk

        # Unrestricted public /api/uploads/tasks/... MUST return 403
        assert app.test_client().get("/api/uploads/tasks/anything.enc").status_code == 403

        # Unauthenticated download blocked (401)
        assert app.test_client().get(file_url).status_code == 401

        # Another student (Nusrat) CANNOT edit Rafiq's task OR download pending task's file!
        assert nusrat_c.get(file_url).status_code == 403
        edit_other = nusrat_c.put(
            f"/api/tasks/{task['id']}",
            json={"title": "Hijacked Task Title"},
            headers=csrf_headers(nusrat_c),
        )
        assert edit_other.status_code == 403

        # Owner (Rafiq) CAN download & receives exact decrypted bytes!
        dl = rafiq_c.get(file_url)
        assert dl.status_code == 200
        assert dl.data == b"secret campus task PDF bytes"
    finally:
        ef = fetch_one("SELECT storage_path FROM encrypted_files WHERE file_id = %s", (file_id,))
        if ef:
            Path(ef["storage_path"]).unlink(missing_ok=True)
        execute("DELETE FROM encrypted_files WHERE file_id = %s", (file_id,))
        execute("DELETE FROM encrypted_records WHERE entity_type = 'encrypted_files' AND entity_id = %s", (file_id,))
        execute("DELETE FROM encrypted_records WHERE entity_type = 'tasks' AND entity_id = %s", (str(task["id"]),))
        execute("DELETE FROM tasks WHERE id = %s", (task["id"],))


def test_key_rotation_preserves_decryption(app):
    rot = rotate_key("ecc_encryption", notes="Automated pytest rotation test")
    assert rot["status"] == "completed"
    assert rot["records_reencrypted"] > 0
    assert rot["records_verified"] == rot["records_reencrypted"]

    # Tasks remain seamlessly decryptable after rotation!
    adm_c, _ = login_client(app, "admin@campuscall.bracu.ac.bd", "Admin@1234")
    tasks = adm_c.get("/api/admin/tasks?page_size=5").get_json()["items"]
    assert len(tasks) > 0
    assert all(t["title"] != "[ENCRYPTED]" for t in tasks)

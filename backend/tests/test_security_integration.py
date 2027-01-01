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
from app.db import execute, fetch_one  # noqa: E402
from app.security.authentication.token_signing import sign_access_token  # noqa: E402
from app.security.authentication.two_factor import TOTP_PERIOD, compute_totp_code  # noqa: E402
from app.security.key_management.key_rotation import rotate_key  # noqa: E402
from app.security.services.integrity_service import compute_role_hmac  # noqa: E402


@pytest.fixture(scope="module")
def app():
    application = create_app()
    application.config.update(TESTING=True)
    yield application


def get_cookie_val(client, name):
    ck = client.get_cookie(name)
    return ck.value if ck else None


def csrf_headers(client):
    tok = get_cookie_val(client, "cc_csrf_token")
    return {"X-CSRF-Token": tok} if tok else {}


def login_client(app, email, password):
    c = app.test_client()
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.get_json()
    return c, r.get_json()


def test_database_stores_no_plaintext_pii(app):
    u = fetch_one("SELECT full_name, username, email, phone, is_encrypted FROM users LIMIT 1")
    assert u["is_encrypted"] is True
    assert u["full_name"] == "[ENCRYPTED]"
    assert u["username"] == "[ENCRYPTED]"
    assert u["email"].endswith("@encrypted.local")
    assert u["phone"] is None

    t = fetch_one("SELECT title, description, location_details, is_encrypted FROM tasks LIMIT 1")
    assert t["is_encrypted"] is True
    assert t["title"] == "[ENCRYPTED]"
    assert t["description"] == "[ENCRYPTED]"
    assert t["location_details"] == "[ENCRYPTED]"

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
    uid = reg.get_json()["user"]["id"]

    try:
        # Enroll 2FA
        enr = c.post("/api/auth/2fa/enroll", headers=csrf_headers(c))
        assert enr.status_code == 200
        secret_b32 = enr.get_json()["secret_manual_entry"]
        assert enr.get_json()["qr_code_data_uri"].startswith("data:image/svg+xml;base64,")

        # Verify enrollment with live OTP
        cur_step = int(time.time() // TOTP_PERIOD)
        otp_now = compute_totp_code(secret_b32, cur_step)
        ver_enr = c.post("/api/auth/2fa/verify-enrollment", json={"otp_code": otp_now}, headers=csrf_headers(c))
        assert ver_enr.status_code == 200, ver_enr.get_json()
        recovery_codes = ver_enr.get_json()["recovery_codes"]
        assert len(recovery_codes) == 8

        # Logout
        c.post("/api/auth/logout", headers=csrf_headers(c))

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

        # Next valid OTP timestep succeeds (simulate +1 drift step allowed!)
        next_otp = compute_totp_code(secret_b32, cur_step + 1)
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

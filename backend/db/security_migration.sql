-- CampusCall Cryptographic Security Migration (non-destructive, idempotent)
-- Adds cryptographic key storage, encrypted envelopes, blind indexes, 2FA,
-- session tracking, encrypted file registry, and security audit tables.

-- 1. Cryptographic Key Metadata & KEK-Protected Private Keys
CREATE TABLE IF NOT EXISTS crypto_keys (
    id                      SERIAL PRIMARY KEY,
    key_id                  VARCHAR(80) NOT NULL UNIQUE,
    algorithm               VARCHAR(40) NOT NULL,
    purpose                 VARCHAR(40) NOT NULL,
    version                 INTEGER NOT NULL,
    public_key_json         JSONB NOT NULL,
    encrypted_private_key   TEXT NOT NULL,
    priv_nonce              TEXT NOT NULL,
    priv_tag                TEXT NOT NULL,
    priv_hmac               VARCHAR(64) NOT NULL,
    status                  VARCHAR(24) NOT NULL DEFAULT 'active',
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    activated_at            TIMESTAMPTZ,
    retired_at              TIMESTAMPTZ,
    CONSTRAINT chk_crypto_key_purpose CHECK (purpose IN ('rsa_encryption', 'ecc_encryption', 'ecc_signing')),
    CONSTRAINT chk_crypto_key_status CHECK (status IN ('active', 'retired', 'compromised')),
    CONSTRAINT uq_crypto_key_purpose_version UNIQUE (purpose, version)
);
CREATE INDEX IF NOT EXISTS idx_crypto_keys_purpose_status ON crypto_keys(purpose, status);

-- 2. Key Rotation History
CREATE TABLE IF NOT EXISTS key_rotation_history (
    id                      SERIAL PRIMARY KEY,
    purpose                 VARCHAR(40) NOT NULL,
    old_key_id              VARCHAR(80) NOT NULL,
    new_key_id              VARCHAR(80) NOT NULL,
    records_reencrypted     INTEGER NOT NULL DEFAULT 0,
    records_verified        INTEGER NOT NULL DEFAULT 0,
    status                  VARCHAR(24) NOT NULL DEFAULT 'completed',
    initiated_by            INTEGER REFERENCES users(id) ON DELETE SET NULL,
    notes                   TEXT NOT NULL DEFAULT '',
    started_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at            TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_key_rotation_started ON key_rotation_history(started_at DESC);

-- 3. User Security State (Blind Indexes, PBKDF2-HMAC-SHA256, TOTP 2FA, Role Integrity)
CREATE TABLE IF NOT EXISTS user_security (
    user_id                     INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    username_blind_index        VARCHAR(64) NOT NULL UNIQUE,
    email_blind_index           VARCHAR(64) NOT NULL UNIQUE,
    student_id_blind_index      VARCHAR(64) UNIQUE,
    password_algo               VARCHAR(40) NOT NULL DEFAULT 'PBKDF2-HMAC-SHA256',
    password_salt               VARCHAR(128) NOT NULL,
    password_hash               VARCHAR(128) NOT NULL,
    password_iterations         INTEGER NOT NULL DEFAULT 600000,
    totp_enabled                BOOLEAN NOT NULL DEFAULT FALSE,
    totp_secret_enc             JSONB,
    totp_pending_secret_enc     JSONB,
    totp_last_timestep          BIGINT,
    totp_failed_attempts        INTEGER NOT NULL DEFAULT 0,
    totp_locked_until           TIMESTAMPTZ,
    recovery_codes_hashes       JSONB NOT NULL DEFAULT '[]'::jsonb,
    recovery_codes_remaining    INTEGER NOT NULL DEFAULT 0,
    role_hmac                   VARCHAR(64) NOT NULL,
    role_hmac_key_version       INTEGER NOT NULL DEFAULT 1,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_user_sec_email_bi ON user_security(email_blind_index);
CREATE INDEX IF NOT EXISTS idx_user_sec_username_bi ON user_security(username_blind_index);

-- 4. Field-Level Pure Asymmetric Encrypted Records (RSA-OAEP-2048 / ECC-ELGAMAL-P256 + HMAC-SHA256)
CREATE TABLE IF NOT EXISTS encrypted_records (
    id                  SERIAL PRIMARY KEY,
    entity_type         VARCHAR(48) NOT NULL,
    entity_id           VARCHAR(64) NOT NULL,
    field_name          VARCHAR(64) NOT NULL,
    ciphertext_b64      TEXT NOT NULL,
    nonce_b64           VARCHAR(32) NOT NULL,
    auth_tag_b64        VARCHAR(32) NOT NULL,
    wrapped_dek_b64     TEXT NOT NULL,
    algorithm           VARCHAR(32) NOT NULL DEFAULT 'RSA-OAEP-2048',
    wrap_algorithm      VARCHAR(40) NOT NULL,
    key_id              VARCHAR(80) NOT NULL REFERENCES crypto_keys(key_id) ON DELETE RESTRICT,
    key_version         INTEGER NOT NULL,
    metadata_json       JSONB NOT NULL DEFAULT '{}'::jsonb,
    hmac_sha256         VARCHAR(64) NOT NULL,
    hmac_version        INTEGER NOT NULL DEFAULT 1,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_encrypted_record_field UNIQUE (entity_type, entity_id, field_name)
);
CREATE INDEX IF NOT EXISTS idx_enc_records_lookup ON encrypted_records(entity_type, entity_id);
CREATE INDEX IF NOT EXISTS idx_enc_records_key_id ON encrypted_records(key_id);

-- 5. Active Authenticated Sessions (ECDSA-P256 signed tokens + Refresh Token Rotation)
CREATE TABLE IF NOT EXISTS user_sessions (
    id                          SERIAL PRIMARY KEY,
    session_id                  VARCHAR(64) NOT NULL UNIQUE,
    user_id                     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    refresh_token_hash          VARCHAR(64) NOT NULL UNIQUE,
    prev_refresh_token_hash     VARCHAR(64),
    csrf_token                  VARCHAR(64) NOT NULL,
    access_jti                  VARCHAR(64) NOT NULL,
    signing_key_id              VARCHAR(80) NOT NULL,
    signing_key_version         INTEGER NOT NULL,
    user_agent                  VARCHAR(255),
    ip_address                  VARCHAR(64),
    is_revoked                  BOOLEAN NOT NULL DEFAULT FALSE,
    revoked_reason              VARCHAR(120),
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_used_at                TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at                  TIMESTAMPTZ NOT NULL,
    revoked_at                  TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_user_sessions_user ON user_sessions(user_id, is_revoked);
CREATE INDEX IF NOT EXISTS idx_user_sessions_sid ON user_sessions(session_id);

-- 6. Pre-Auth 2FA Login Challenges (prevents issuing session before both factors pass)
CREATE TABLE IF NOT EXISTS auth_challenges (
    id              SERIAL PRIMARY KEY,
    challenge_id    VARCHAR(64) NOT NULL UNIQUE,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    purpose         VARCHAR(32) NOT NULL DEFAULT 'login_2fa',
    attempts        INTEGER NOT NULL DEFAULT 0,
    max_attempts    INTEGER NOT NULL DEFAULT 5,
    is_consumed     BOOLEAN NOT NULL DEFAULT FALSE,
    expires_at      TIMESTAMPTZ NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_auth_challenges_cid ON auth_challenges(challenge_id);

-- 7. Encrypted Uploaded Files Registry
CREATE TABLE IF NOT EXISTS encrypted_files (
    id                  SERIAL PRIMARY KEY,
    file_id             VARCHAR(64) NOT NULL UNIQUE,
    subdir              VARCHAR(32) NOT NULL,
    owner_id            INTEGER REFERENCES users(id) ON DELETE SET NULL,
    entity_type         VARCHAR(40) NOT NULL,
    entity_id           INTEGER,
    original_name_enc   TEXT NOT NULL,
    mime_type           VARCHAR(120) NOT NULL,
    storage_path        TEXT NOT NULL,
    ciphertext_sha256   VARCHAR(64) NOT NULL,
    nonce_b64           VARCHAR(32) NOT NULL,
    auth_tag_b64        VARCHAR(32) NOT NULL,
    wrapped_dek_b64     TEXT NOT NULL,
    wrap_algorithm      VARCHAR(40) NOT NULL,
    key_id              VARCHAR(80) NOT NULL REFERENCES crypto_keys(key_id) ON DELETE RESTRICT,
    key_version         INTEGER NOT NULL,
    hmac_sha256         VARCHAR(64) NOT NULL,
    size_bytes          INTEGER NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_enc_files_file_id ON encrypted_files(file_id);

-- 8. Security Audit Logs (NEVER logs secrets, passwords, OTPs, tokens, or plaintext PII)
CREATE TABLE IF NOT EXISTS security_audit_logs (
    id              SERIAL PRIMARY KEY,
    event_id        VARCHAR(40) NOT NULL UNIQUE,
    user_id         INTEGER REFERENCES users(id) ON DELETE SET NULL,
    event_type      VARCHAR(64) NOT NULL,
    severity        VARCHAR(16) NOT NULL DEFAULT 'info',
    outcome         VARCHAR(16) NOT NULL DEFAULT 'success',
    ip_address      VARCHAR(64),
    user_agent      VARCHAR(255),
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_sec_audit_outcome CHECK (outcome IN ('success', 'failure', 'blocked')),
    CONSTRAINT chk_sec_audit_severity CHECK (severity IN ('info', 'warning', 'critical'))
);
CREATE INDEX IF NOT EXISTS idx_sec_audit_created ON security_audit_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_sec_audit_event_type ON security_audit_logs(event_type);
CREATE INDEX IF NOT EXISTS idx_sec_audit_user_id ON security_audit_logs(user_id);

-- Non-destructive columns on existing tables
ALTER TABLE users ADD COLUMN IF NOT EXISTS username VARCHAR(120);
ALTER TABLE users ADD COLUMN IF NOT EXISTS is_encrypted BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE tasks ADD COLUMN IF NOT EXISTS is_encrypted BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE task_submissions ADD COLUMN IF NOT EXISTS is_encrypted BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE business_partners ADD COLUMN IF NOT EXISTS is_encrypted BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE notifications ADD COLUMN IF NOT EXISTS is_encrypted BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE activity_logs ADD COLUMN IF NOT EXISTS is_encrypted BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE contact_messages ADD COLUMN IF NOT EXISTS is_encrypted BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS is_encrypted BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE moderation_actions ADD COLUMN IF NOT EXISTS is_encrypted BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE task_reports ADD COLUMN IF NOT EXISTS is_encrypted BOOLEAN NOT NULL DEFAULT FALSE;

-- Updated_at triggers for new mutable security tables
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['user_security', 'encrypted_records'] LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_updated_at ON %I;', tbl, tbl);
        EXECUTE format(
            'CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION set_updated_at();',
            tbl, tbl
        );
    END LOOP;
END $$;

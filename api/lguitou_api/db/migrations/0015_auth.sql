-- Login by e-mail code, and sessions (docs/decisions/0009, P1).
-- Only keyed or hashed forms of codes and tokens are kept.

ALTER TABLE users ADD COLUMN terms_version text;
ALTER TABLE users ADD COLUMN terms_accepted_at timestamptz;

CREATE TABLE otp_codes (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- No link to users: a code is asked for before the account exists.
    email text NOT NULL CHECK (email = lower(email)),
    -- HMAC-SHA256 of address and code, with a key kept outside the database.
    code_mac text NOT NULL CHECK (code_mac ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    attempts smallint NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 5),
    -- Used, or replaced by a newer code.
    closed_at timestamptz
);

CREATE INDEX otp_codes_email_idx ON otp_codes (email, created_at DESC);
CREATE INDEX otp_codes_created_idx ON otp_codes (created_at);

CREATE TABLE sessions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- SHA-256 of the cookie. The cookie itself is never stored.
    token_hash text NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    user_id bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    device_id bigint REFERENCES devices (id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz
);

CREATE INDEX sessions_user_idx ON sessions (user_id) WHERE revoked_at IS NULL;

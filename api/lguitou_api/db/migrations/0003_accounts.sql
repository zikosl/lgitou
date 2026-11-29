-- Accounts, devices and the search log.
-- Personal data: add nothing here without the juriste's OK.
-- Deleting a users row must erase everything tied to the person.

CREATE TABLE users (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text UNIQUE CHECK (email = lower(email)),
    google_sub text UNIQUE,
    telegram_user_id bigint UNIQUE,
    locale text NOT NULL DEFAULT 'ar' CHECK (locale IN ('ar', 'fr', 'en')),
    -- Optional onboarding answers.
    wilaya_code smallint CHECK (wilaya_code BETWEEN 1 AND 99),
    sells_category_id integer REFERENCES categories (id) ON DELETE SET NULL,
    -- Signup time: the free plan's 30-day periods and trial week start here.
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (
        email IS NOT NULL
        OR google_sub IS NOT NULL
        OR telegram_user_id IS NOT NULL
    )
);

CREATE TABLE devices (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    -- Hash of a random device id. Never the raw id.
    device_hash text NOT NULL CHECK (char_length(device_hash) BETWEEN 32 AND 128),
    first_seen_at timestamptz NOT NULL DEFAULT now(),
    last_seen_at timestamptz NOT NULL DEFAULT now(),
    revoked_at timestamptz
);

CREATE UNIQUE INDEX devices_active_idx ON devices (user_id, device_hash)
    WHERE revoked_at IS NULL;
-- Counts accounts per device (free plan farming).
CREATE INDEX devices_hash_idx ON devices (device_hash);

-- No column may ever hold a search photo, its address, hash or embedding.
CREATE TABLE searches (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id bigint REFERENCES users (id) ON DELETE CASCADE,
    device_id bigint REFERENCES devices (id) ON DELETE SET NULL,
    kind text NOT NULL CHECK (kind IN ('photo', 'name')),
    -- Typed words only.
    query_text text CHECK (char_length(query_text) <= 200),
    category_id integer REFERENCES categories (id) ON DELETE SET NULL,
    best_tier smallint NOT NULL CHECK (best_tier BETWEEN 1 AND 5),
    results_count integer NOT NULL DEFAULT 0 CHECK (results_count >= 0),
    counted boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (kind = 'photo' OR query_text IS NOT NULL),
    -- Decision 0003: a search that showed no offer is never counted.
    CHECK (NOT counted OR results_count > 0)
);

CREATE INDEX searches_user_idx ON searches (user_id, created_at DESC);
CREATE INDEX searches_not_found_idx ON searches (created_at)
    WHERE best_tier = 5;

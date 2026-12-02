-- Arrival alerts by Telegram bot (task 22, council cto + juriste 2026-12-02).
-- chat_id is personal data (law 18-07): stored only after a consent with its
-- timestamp and text version, erased with the account, on /stop, and when
-- Telegram says the bot is blocked. No username, no phone.

CREATE TABLE telegram_links (
    user_id bigint PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    -- NULL until the user opens the bot with the single-use token.
    chat_id bigint UNIQUE,
    consent_at timestamptz NOT NULL,
    consent_version text NOT NULL CHECK (char_length(consent_version) BETWEEN 1 AND 20),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active')),
    linked_at timestamptz,
    CHECK ((status = 'active') = (chat_id IS NOT NULL))
);

-- Only the hash of the token is kept. One use, 15 minutes.
CREATE TABLE telegram_link_tokens (
    token_hash text PRIMARY KEY CHECK (char_length(token_hash) = 64),
    user_id bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL,
    used_at timestamptz
);

CREATE INDEX telegram_link_tokens_user_idx ON telegram_link_tokens (user_id);

CREATE TABLE alerts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    query text NOT NULL CHECK (char_length(query) BETWEEN 2 AND 80),
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX alerts_user_idx ON alerts (user_id);

-- Outbox: written by the scan, read by the worker. One offer once per alert.
-- The row keeps no title, price or contact: read from the offer when sent.
CREATE TABLE alert_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    alert_id bigint NOT NULL REFERENCES alerts (id) ON DELETE CASCADE,
    offer_id bigint NOT NULL REFERENCES offers (id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    sent_at timestamptz,
    UNIQUE (alert_id, offer_id)
);

CREATE INDEX alert_events_pending_idx ON alert_events (created_at) WHERE sent_at IS NULL;

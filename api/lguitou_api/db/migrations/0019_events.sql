-- Product events for the dashboard (task 18): what the seller saw or pressed.
-- No personal data: no free text, number, email, photo or hash. props holds a
-- few keys with fixed values, checked in code (accounts/events.py).
-- Deleting a users row erases its events.

CREATE TABLE events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id bigint REFERENCES users (id) ON DELETE CASCADE,
    device_id bigint REFERENCES devices (id) ON DELETE SET NULL,
    name text NOT NULL CHECK (name IN (
        'quota_wall_seen',
        'upgrade_whatsapp_click',
        'upgrade_panel_open',
        'save_offer',
        'search_zero_result_seen',
        'plan_view'
    )),
    props jsonb NOT NULL DEFAULT '{}' CHECK (
        jsonb_typeof(props) = 'object' AND octet_length(props::text) <= 1024
    ),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX events_name_idx ON events (name, created_at);
CREATE INDEX events_user_idx ON events (user_id);

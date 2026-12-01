-- "Report this offer" (docs/review/package-final.md, section 10). No account yet:
-- nothing about the person who reports is kept, only what they chose and wrote.

CREATE TABLE reports (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Offers are deleted by a new reading or after 60 days: the report stays.
    offer_id bigint REFERENCES offers (id) ON DELETE SET NULL,
    channel_id integer NOT NULL REFERENCES channels (id) ON DELETE CASCADE,
    -- The post as it was shown, kept to check the report after the offer left.
    post_url text NOT NULL,
    reason text NOT NULL
        CHECK (reason IN ('price', 'sold_out', 'wrong_info', 'scam', 'removal', 'other')),
    note text CHECK (char_length(note) <= 500),
    status text NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'handled', 'dismissed')),
    created_at timestamptz NOT NULL DEFAULT now(),
    handled_at timestamptz,
    CHECK ((status = 'open') = (handled_at IS NULL))
);

CREATE INDEX reports_status_created_idx ON reports (status, created_at);
CREATE INDEX reports_offer_idx ON reports (offer_id);
CREATE INDEX reports_created_idx ON reports (created_at);

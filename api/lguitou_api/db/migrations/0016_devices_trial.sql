-- Devices and the trial week (docs/decisions/0009, P2).

-- Revoked because another device took its place: counted for the weekly limit.
ALTER TABLE devices ADD COLUMN swapped boolean NOT NULL DEFAULT false;

-- The trial week is given once per device and per address.
ALTER TABLE users ADD COLUMN trial_eligible boolean NOT NULL DEFAULT false;

-- Outlives the account, so that deleting it does not give a new week. No user id
-- and no readable address: a keyed form of it, and of the device. Deleted after
-- 90 days.
CREATE TABLE trial_claims (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email_mac text NOT NULL CHECK (email_mac ~ '^[0-9a-f]{64}$'),
    device_hash text NOT NULL CHECK (char_length(device_hash) BETWEEN 32 AND 128),
    claimed_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX trial_claims_email_idx ON trial_claims (email_mac);
CREATE INDEX trial_claims_device_idx ON trial_claims (device_hash);
CREATE INDEX trial_claims_claimed_idx ON trial_claims (claimed_at);

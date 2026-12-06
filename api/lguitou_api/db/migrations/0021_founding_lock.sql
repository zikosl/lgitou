-- Founding price lock (decision 0001; docs/review/package-final.md).
--
-- 'founder': one of the first payers, who has renewed in time ever since.
-- 'price_locked_at': the date whose price list this plan keeps for that seller.

ALTER TABLE subscriptions
    ADD COLUMN founder boolean NOT NULL DEFAULT false,
    ADD COLUMN price_locked_at timestamptz,
    ADD CHECK (NOT founder OR source = 'paid'),
    ADD CHECK (price_locked_at IS NULL OR founder);

-- Payments recorded before this migration, inside the offer.
UPDATE subscriptions SET founder = true, price_locked_at = activated_at
WHERE source = 'paid' AND activated_at < '2027-04-01 00:00:00+01';

CREATE OR REPLACE FUNCTION guard_subscription_period() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF ROW(NEW.plan_code, NEW.entitlements_id, NEW.accounts, NEW.source,
               NEW.price_id, NEW.duration_days, NEW.activated_at, NEW.starts_at,
               NEW.founder, NEW.price_locked_at)
           IS DISTINCT FROM
           ROW(OLD.plan_code, OLD.entitlements_id, OLD.accounts, OLD.source,
               OLD.price_id, OLD.duration_days, OLD.activated_at, OLD.starts_at,
               OLD.founder, OLD.price_locked_at)
        THEN
            RAISE EXCEPTION 'the terms of a subscription are frozen'
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        IF NEW.owner_user_id IS NOT NULL
           AND NEW.owner_user_id IS DISTINCT FROM OLD.owner_user_id THEN
            RAISE EXCEPTION 'a subscription cannot change owner'
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        IF NEW.extension_days < OLD.extension_days THEN
            RAISE EXCEPTION 'a subscription period cannot be shortened'
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        IF OLD.cancelled_at IS NOT NULL
           AND NEW.cancelled_at IS DISTINCT FROM OLD.cancelled_at THEN
            RAISE EXCEPTION 'a cancellation is final'
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    NEW.ends_at := NEW.starts_at
        + make_interval(hours => 24 * (NEW.duration_days + NEW.extension_days));
    RETURN NEW;
END;
$$;

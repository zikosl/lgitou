-- Plans, prices, subscriptions and quota counters (decisions 0001 and 0003).
--
-- Limits and prices are versioned rows that are never edited. A change is a new
-- version that takes effect at least 15 days after it is recorded. A paid
-- subscription points at the exact rows it was sold with, so later versions do
-- not touch it. A free account uses the newest 'free' version already effective.

CREATE TABLE plans (
    code text PRIMARY KEY CHECK (code ~ '^[a-z]+$'),
    -- Higher means a bigger plan.
    sort_order smallint NOT NULL UNIQUE,
    name_ar text NOT NULL,
    name_fr text NOT NULL
);

-- All limits and features of one plan version. NULL = no limit.
-- Wholesaler identity, channel link and contact are never gated: no column for it.
CREATE TABLE plan_entitlements (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    plan_code text NOT NULL REFERENCES plans (code),
    version integer NOT NULL CHECK (version >= 1),
    announced_at timestamptz NOT NULL DEFAULT now(),
    effective_from timestamptz NOT NULL,
    -- Accounts covered by one purchase. Quotas below are per account.
    accounts smallint NOT NULL CHECK (accounts >= 1),
    photo_week integer NOT NULL CHECK (photo_week >= 0),
    photo_month integer NOT NULL CHECK (photo_month >= 0),
    name_week integer NOT NULL CHECK (name_week >= 0),
    name_month integer NOT NULL CHECK (name_month >= 0),
    offers_per_search smallint CHECK (offers_per_search >= 1),
    comparison boolean NOT NULL,
    similar_products boolean NOT NULL,
    -- 0 = no price history.
    price_history_days integer CHECK (price_history_days >= 0),
    arrived_today_feed text NOT NULL
        CHECK (arrived_today_feed IN ('preview', 'daily', 'live')),
    arrived_today_limit smallint CHECK (arrived_today_limit >= 1),
    arrived_today_filters boolean NOT NULL,
    alerts_max integer NOT NULL CHECK (alerts_max >= 0),
    saved_max integer NOT NULL CHECK (saved_max >= 0),
    devices_max smallint NOT NULL CHECK (devices_max >= 1),
    active_sessions_max smallint NOT NULL CHECK (active_sessions_max >= 1),
    device_swaps_week smallint NOT NULL CHECK (device_swaps_week >= 0),
    csv_export boolean NOT NULL,
    priority_support boolean NOT NULL,
    -- First days after signup with full results and comparison.
    trial_days smallint NOT NULL DEFAULT 0 CHECK (trial_days >= 0),
    UNIQUE (plan_code, version),
    UNIQUE (plan_code, id, accounts),
    CHECK (photo_week <= photo_month),
    CHECK (name_week <= name_month),
    CHECK (active_sessions_max <= devices_max),
    CHECK (version = 1 OR effective_from >= announced_at + interval '360 hours')
);

CREATE TABLE plan_prices (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    plan_code text NOT NULL REFERENCES plans (code) CHECK (plan_code <> 'free'),
    -- Prepaid fixed periods only: no yearly plan, no auto-renewal.
    duration_days smallint NOT NULL CHECK (duration_days IN (30, 90)),
    version integer NOT NULL CHECK (version >= 1),
    -- Final price (TTC) for the whole purchase.
    price_dzd integer NOT NULL CHECK (price_dzd > 0),
    announced_at timestamptz NOT NULL DEFAULT now(),
    effective_from timestamptz NOT NULL,
    UNIQUE (plan_code, duration_days, version),
    UNIQUE (plan_code, duration_days, id),
    CHECK (version = 1 OR effective_from >= announced_at + interval '360 hours')
);

-- The database sets the announcement time, so the notice cannot be backdated.
CREATE FUNCTION stamp_plan_announcement() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.version > 1 THEN
        NEW.announced_at := now();
    END IF;
    RETURN NEW;
END;
$$;

CREATE FUNCTION reject_plan_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% rows are immutable: insert a new version', TG_TABLE_NAME
        USING ERRCODE = 'integrity_constraint_violation';
END;
$$;

CREATE TRIGGER plan_entitlements_stamp
    BEFORE INSERT ON plan_entitlements
    FOR EACH ROW EXECUTE FUNCTION stamp_plan_announcement();
CREATE TRIGGER plan_entitlements_immutable
    BEFORE UPDATE OR DELETE ON plan_entitlements
    FOR EACH ROW EXECUTE FUNCTION reject_plan_change();
CREATE TRIGGER plan_prices_stamp
    BEFORE INSERT ON plan_prices
    FOR EACH ROW EXECUTE FUNCTION stamp_plan_announcement();
CREATE TRIGGER plan_prices_immutable
    BEFORE UPDATE OR DELETE ON plan_prices
    FOR EACH ROW EXECUTE FUNCTION reject_plan_change();

CREATE TABLE subscriptions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Buyer. NULL once that account is deleted; other seats keep their period.
    owner_user_id bigint REFERENCES users (id) ON DELETE SET NULL,
    plan_code text NOT NULL CHECK (plan_code <> 'free'),
    entitlements_id integer NOT NULL,
    accounts smallint NOT NULL,
    -- 'grant' = given without payment (closed beta).
    source text NOT NULL CHECK (source IN ('paid', 'grant')),
    price_id integer,
    duration_days smallint NOT NULL CHECK (duration_days IN (30, 90)),
    -- Days added as a remedy (outage, late activation). Never removed.
    extension_days smallint NOT NULL DEFAULT 0 CHECK (extension_days >= 0),
    activated_at timestamptz NOT NULL DEFAULT now(),
    -- Later than activated_at for an early renewal: the old end date.
    starts_at timestamptz NOT NULL DEFAULT now(),
    -- Always computed by the trigger below.
    ends_at timestamptz NOT NULL,
    cancelled_at timestamptz,
    UNIQUE (id, accounts),
    CHECK (starts_at >= activated_at),
    CHECK ((source = 'paid') = (price_id IS NOT NULL)),
    FOREIGN KEY (plan_code, entitlements_id, accounts)
        REFERENCES plan_entitlements (plan_code, id, accounts),
    FOREIGN KEY (plan_code, duration_days, price_id)
        REFERENCES plan_prices (plan_code, duration_days, id)
);

CREATE INDEX subscriptions_owner_idx ON subscriptions (owner_user_id);

CREATE FUNCTION guard_subscription_period() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF ROW(NEW.plan_code, NEW.entitlements_id, NEW.accounts, NEW.source,
               NEW.price_id, NEW.duration_days, NEW.activated_at, NEW.starts_at)
           IS DISTINCT FROM
           ROW(OLD.plan_code, OLD.entitlements_id, OLD.accounts, OLD.source,
               OLD.price_id, OLD.duration_days, OLD.activated_at, OLD.starts_at)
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

CREATE TRIGGER subscriptions_guard
    BEFORE INSERT OR UPDATE ON subscriptions
    FOR EACH ROW EXECUTE FUNCTION guard_subscription_period();

-- Accounts that benefit from a subscription, the buyer included.
CREATE TABLE subscription_members (
    subscription_id bigint NOT NULL,
    seat_no smallint NOT NULL,
    accounts smallint NOT NULL,
    user_id bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    PRIMARY KEY (subscription_id, seat_no),
    UNIQUE (subscription_id, user_id),
    CHECK (seat_no BETWEEN 1 AND accounts),
    FOREIGN KEY (subscription_id, accounts)
        REFERENCES subscriptions (id, accounts) ON DELETE CASCADE
);

CREATE INDEX subscription_members_user_idx ON subscription_members (user_id);

-- One row per account and search kind, updated in a single atomic statement.
CREATE TABLE usage_counters (
    user_id bigint NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    kind text NOT NULL CHECK (kind IN ('photo', 'name')),
    -- The Sunday (Africa/Algiers calendar) that opened the counted week.
    week_start date NOT NULL CHECK (EXTRACT(ISODOW FROM week_start) = 7),
    week_count integer NOT NULL DEFAULT 0 CHECK (week_count >= 0),
    -- Start of the counted 30-day period: signup or activation + n * 30 days.
    period_start timestamptz NOT NULL,
    period_count integer NOT NULL DEFAULT 0 CHECK (period_count >= 0),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, kind)
);

-- Hidden anti-abuse thresholds enforced in Redis. Not plan limits.
-- 'account' applies to an account or a device; 'any' counts both kinds together.
CREATE TABLE burst_limits (
    subject text NOT NULL CHECK (subject IN ('account', 'ip')),
    kind text NOT NULL CHECK (kind IN ('photo', 'name', 'any')),
    window_seconds integer NOT NULL CHECK (window_seconds > 0),
    max_hits integer NOT NULL CHECK (max_hits > 0),
    PRIMARY KEY (subject, kind, window_seconds)
);

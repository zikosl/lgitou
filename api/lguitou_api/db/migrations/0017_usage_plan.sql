-- Counters start again when the plan in force changes (docs/decisions/0009, P4).
-- 0 = the free plan.
ALTER TABLE usage_counters ADD COLUMN subscription_id bigint NOT NULL DEFAULT 0;

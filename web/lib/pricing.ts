import { fill } from "./format.ts";
import type { Dictionary } from "./i18n.ts";
import type { ListedPlan, PlanCode } from "./types.ts";

// The month spread over 30 days, rounded down: a week's limit over 7 days would
// promise more than the month allows. An estimate, worded as one.
const perDay = (month: number) => Math.max(1, Math.floor(month / 30));

// The lines of one plan card, from the limits the API enforces. Features that are
// not built are never listed here (text.pricing.soon names them).
export function planLines(text: Dictionary, plan: ListedPlan): string[] {
  const t = text.pricing;
  const lines = [
    fill(t.photo, { week: plan.photo_week, month: plan.photo_month, day: perDay(plan.photo_month) }),
    fill(t.name, { week: plan.name_week, month: plan.name_month, day: perDay(plan.name_month) }),
    plan.offers_per_search === null
      ? t.offersAll
      : fill(t.offersSome, { n: plan.offers_per_search }),
  ];
  if (plan.comparison) lines.push(t.compare);
  if (plan.similar_products) lines.push(t.similar);
  lines.push(
    plan.arrived_today_limit === null
      ? t.todayAll
      : fill(t.todaySome, { n: plan.arrived_today_limit }),
  );
  if (plan.arrived_today_filters) lines.push(t.todayFilters);
  lines.push(fill(t.alerts, { n: plan.alerts_max }));
  lines.push(fill(t.saved, { n: plan.saved_max }));
  lines.push(plan.devices_max > 1 ? t.deviceTwo : t.deviceOne);
  if (plan.accounts > 1) lines.push(fill(t.accounts, { n: plan.accounts }));
  return lines;
}

const PAID: readonly PlanCode[] = ["debutant", "pro", "business"];

// "?plan=pro&days=90" in the address. Anything else keeps the defaults.
export function startChoice(
  search: string,
  preselected: number,
): { plan: PlanCode | null; days: number } {
  const query = new URLSearchParams(search);
  const days = Number(query.get("days"));
  const plan = query.get("plan") as PlanCode;
  return {
    plan: PAID.includes(plan) ? plan : null,
    days: days === 30 || days === 90 ? days : preselected,
  };
}

import { fill } from "./format.ts";
import type { Dictionary } from "./i18n.ts";
import type { PlanCode } from "./types.ts";

// What each plan holds besides the search counters. The values are those of
// plan_entitlements (api/lguitou_api/db/seed.py, docs/decisions/0001-pricing.md).
interface Perks {
  compare: boolean;
  fullToday: boolean;
  similar: boolean;
  todayFilters: boolean;
  saved: number;
  devices: number;
  accounts: number;
}

export const PERKS: Record<PlanCode, Perks> = {
  free: { compare: false, fullToday: false, similar: false, todayFilters: false, saved: 10, devices: 1, accounts: 1 },
  debutant: { compare: true, fullToday: true, similar: false, todayFilters: false, saved: 50, devices: 1, accounts: 1 },
  pro: { compare: true, fullToday: true, similar: true, todayFilters: true, saved: 500, devices: 2, accounts: 1 },
  business: { compare: true, fullToday: true, similar: true, todayFilters: true, saved: 500, devices: 2, accounts: 3 },
};

// The lines that say what the next plan adds to the current one.
export function gains(text: Dictionary, current: PlanCode, next: PlanCode): string[] {
  const from = PERKS[current];
  const to = PERKS[next];
  const lines: string[] = [];
  if (to.compare && !from.compare) lines.push(text.plan.gain.compare);
  if (to.fullToday && !from.fullToday) lines.push(text.plan.gain.today);
  if (to.similar && !from.similar) lines.push(text.plan.gain.similar);
  if (to.todayFilters && !from.todayFilters) lines.push(text.plan.gain.filters);
  if (to.saved > from.saved) {
    lines.push(fill(text.plan.gain.saved, { n: to.saved, m: from.saved }));
  }
  if (to.devices > from.devices) lines.push(text.plan.gain.devices);
  if (to.accounts > from.accounts) lines.push(text.plan.gain.accounts);
  return lines;
}

export const devicesLine = (text: Dictionary, code: PlanCode) =>
  PERKS[code].devices > 1 ? text.plan.devicesTwo : text.plan.devicesOne;

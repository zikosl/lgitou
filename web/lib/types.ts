// The answers of the API (api/lguitou_api/search/api.py).

export type PriceUnit =
  | "piece"
  | "dozen"
  | "carton"
  | "pack"
  | "kg"
  | "meter"
  | "other";

export interface Offer {
  id: number;
  product_id: number | null;
  title: string | null;
  price_dzd: number | null;
  price_unit: PriceUnit | null;
  units_per_price: number | null;
  piece_price_dzd: number | null;
  min_qty: number | null;
  // What min_qty counts, null when the post does not say.
  min_qty_unit: PriceUnit | null;
  variants: { colors?: string[]; sizes?: string[] };
  wilaya_code: number | null;
  posted_at: string;
  age_days: number;
  old: boolean;
  channel: string;
  post_url: string;
  wholesaler: string | null;
  verified: boolean;
  contact_phones: string[];
  contact_handle: string | null;
  image_url: string | null;
}

export interface Group {
  tier: 1 | 2 | 3 | 4;
  product_id: number | null;
  similarity: number | null;
  sellers: number;
  offers: Offer[];
}

export interface TodayFeed {
  // Algiers date of the offers shown, null when the whole week is empty.
  day: string | null;
  // False: nothing arrived today, "day" is an earlier one.
  is_today: boolean;
  total_groups: number;
  total_offers: number;
  groups: { product_id: number | null; sellers: number; offers: Offer[] }[];
  next_offset: number | null;
  // True: the plan shows the first products only, total_groups says how many.
  limited?: boolean;
  cheapest_first?: boolean;
}

export const REPORT_REASONS = [
  "price",
  "sold_out",
  "wrong_info",
  "scam",
  "removal",
  "other",
] as const;
export type ReportReason = (typeof REPORT_REASONS)[number];

export interface User {
  email: string | null;
  created_at: string;
}

export interface Usage {
  week_left: number;
  week_limit: number;
  month_left: number;
  month_limit: number;
  week_resets_at: string;
  month_resets_at: string;
}

export type PlanCode = "free" | "debutant" | "pro" | "business";

export interface PlanInfo {
  code: PlanCode;
  ends_at: string | null;
  // Set during the trial week.
  trial_until: string | null;
  photo: Usage;
  name: Usage;
}

export interface Me {
  // False: this copy asks for no login and sets no limit.
  accounts: boolean;
  user: User | null;
  plan?: PlanInfo | null;
}

// Real count of payers; the lock ends at the limit or on `until`.
export interface Founding {
  open: boolean;
  taken: number;
  limit: number;
  until: string;
}

export interface ListedPlan {
  code: PlanCode;
  accounts: number;
  photo_week: number;
  photo_month: number;
  name_week: number;
  name_month: number;
  // null: no limit.
  offers_per_search: number | null;
  comparison: boolean;
  similar_products: boolean;
  arrived_today_limit: number | null;
  arrived_today_filters: boolean;
  alerts_max: number;
  saved_max: number;
  devices_max: number;
  trial_days: number;
  // Days -> DA for this visitor. Empty for the free plan.
  prices: Record<string, number>;
  locked: boolean;
}

export interface PriceList {
  plans: ListedPlan[];
  founding: Founding;
  current: PlanCode | null;
  preselected: number;
  whatsapp: string | null;
}

export interface Upgrade {
  current: PlanCode;
  // null at the biggest plan.
  next: {
    code: PlanCode;
    photo_week: number;
    photo_month: number;
    name_week: number;
    name_month: number;
    prices: Record<string, number>;
  } | null;
  preselected: number;
  // null: payment is not open, no button.
  whatsapp: string | null;
}

export interface Saved {
  id: number;
  saved_at: string;
  title: string | null;
  post_url: string;
  // null: the offer is no longer there.
  offer: Offer | null;
}

export interface AlertItem {
  id: number;
  query: string;
  created_at: string;
}

export interface AlertList {
  items: AlertItem[];
  max: number;
  telegram: "none" | "pending" | "active";
}

export interface SavedList {
  items: Saved[];
  max: number;
}

export interface Login {
  user: User;
  new_account: boolean;
}

export interface SearchResults {
  best_tier: 1 | 2 | 3 | 4 | 5;
  category: string | null;
  only_old: boolean;
  offers_count: number;
  groups: Group[];
  // Offers a paid plan would show too, and similar products outside this plan.
  more_offers?: number;
  similar_hidden?: number;
  // False: offers come newest first.
  cheapest_first?: boolean;
  usage?: Usage | null;
}

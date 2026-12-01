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

export interface Me {
  // False: this copy asks for no login and sets no limit.
  accounts: boolean;
  user: User | null;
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
}

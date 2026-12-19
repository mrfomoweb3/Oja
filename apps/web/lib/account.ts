/** Member profile types shared by the /me page, its form and its server actions. */
import type { Lang } from "./types";

export type Role = "farmer" | "buyer" | "shopper" | "vendor" | "admin";

export interface BuyerDetails {
  buyer_type: string | null;
  commodities: string[];
  states_served: string[];
  max_qty: number | null;
  can_pickup: boolean;
}

export interface VendorDetails {
  categories: string[];
  account_name: string | null;
  social_handle: string | null;
  years_active: number | null;
}

export interface Profile {
  id: string;
  role: Role;
  display_name: string | null;
  preferred_language: Lang;
  prefers_voice: boolean;
  voice_always: boolean;
  location_text: string | null;
  shared_map_pin: boolean;
  state: string | null;
  has_phone: boolean;
  consent_at: string | null;
  member_since: string;
  channel: string;
  buyer: BuyerDetails | null;
  vendor: VendorDetails | null;
}

export interface ActivityItem {
  kind: "own" | "invited";
  id: string;
  status: string;
  title: string | null; // in the member's language
  title_en: string | null;
  quantity: number | null;
  unit: string | null;
  unit_label: string | null; // English, agrees with quantity ("bags")
  location: string | null;
  created_at: string;
  deal_price_ngn?: number | null;
  board_path?: string | null;
  won?: boolean;
  your_best_offer_ngn?: number | null;
}

export interface ProfileOptions {
  languages: { id: Lang; label: string }[];
  buyer_types: string[];
  commodities: { id: string; label: string }[];
  states: string[];
}

export const ROLE_LABEL: Record<Role, string> = {
  farmer: "Farmer",
  buyer: "Buyer",
  shopper: "Shopper",
  vendor: "Online vendor",
  admin: "Admin",
};

export const BUYER_TYPE_LABEL: Record<string, string> = {
  aggregator: "Aggregator",
  processor: "Processor",
  restaurant: "Restaurant or caterer",
  trader: "Market trader",
  other: "Other",
};

export type FormState = { ok?: string; error?: string } | null;

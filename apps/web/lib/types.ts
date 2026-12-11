// Mirrors apps/api/oja/board.py snapshot(). Public-safe: no names, phones or chat ids.
export type Lang = "yo" | "ha" | "ig" | "pcm" | "en";

export interface BoardMessage {
  dir: "in" | "out";
  text: string | null;
  lang: string | null;
  at: string;
  gloss: string | null;
  voice: boolean;
}

export interface BoardThread {
  id: string;
  alias: string;
  lang: Lang | null;
  state: string | null;
  status: string; // invited | engaged | offer_made | countered | best | confirming | won | released | declined | timeout | paused
  raw_status: string;
  best_offer_ngn: number | null;
  our_ask_ngn: number | null;
  rounds: number;
  simulated: boolean;
  paused: boolean;
  trail: number[]; // this buyer's offers, in order
  messages: BoardMessage[];
}

export interface TimelineItem {
  id: number;
  at: string;
  node: string;
  text: string;
  thread: string | null;
}

export interface Board {
  listing: {
    id: string;
    status: string;
    mode: string;
    commodity: { id: string | null; en: string; local: string };
    quantity: number | null;
    unit: { id: string | null; en: string; one_en: string; local: string };
    location: string | null;
    state: string | null;
    floor_ngn: number | null;
    target_ngn: number | null;
    opening_ask_ngn: number | null;
    activated_at: string | null;
    deadline_at: string;
    owner: { first_name: string | null; lang: Lang };
    source: { text: string | null; gloss: string | null; lang: string | null; has_audio: boolean } | null;
  };
  threads: BoardThread[];
  best: {
    thread_id: string;
    alias: string;
    amount_ngn: number;
    vs_floor_pct: number | null;
    first_offer_ngn: number | null;
    uplift_pct: number | null;
  } | null;
  deal: {
    price_ngn: number;
    total_ngn: number;
    quantity: number;
    alias: string | null;
    has_sheet: boolean;
    uplift_pct: number | null;
    vs_floor_pct: number | null;
  } | null;
  simulated: boolean;
  timeline: TimelineItem[];
}

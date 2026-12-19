"use client";

import { useCallback, useEffect, useState } from "react";
import { API_BASE } from "./format";

const KEY = "oja.admin.token";

/** Admin bearer token kept for this browser tab only (sessionStorage), never in the URL. */
export function useAdminToken() {
  const [token, setTokenState] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setTokenState(sessionStorage.getItem(KEY));
    setReady(true);
  }, []);
  const setToken = useCallback((t: string | null) => {
    if (t) sessionStorage.setItem(KEY, t);
    else sessionStorage.removeItem(KEY);
    setTokenState(t);
  }, []);
  return { token, setToken, ready };
}

export class AdminError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function adminFetch<T>(token: string, path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!r.ok) {
    const msg =
      r.status === 401
        ? "That admin token was not accepted."
        : r.status === 503
          ? "Admin is switched off on the server (ADMIN_API_TOKEN is not set)."
          : `The server answered ${r.status}.`;
    throw new AdminError(r.status, msg);
  }
  const ct = r.headers.get("content-type") ?? "";
  return (ct.includes("json") ? r.json() : r.blob()) as Promise<T>;
}

export interface AdminListing {
  id: string;
  status: string;
  commodity_id: string | null;
  commodity: string | null; // English label
  mode: "sell" | "buy";
  quantity: number | null;
  unit: string | null;
  unit_label: string | null; // English, agrees with quantity
  location: string | null;
  floor_ngn: number | null;
  created_at: string;
  owner: string | null;
  owner_lang: string;
  threads: number;
  share_token: string;
  deal_price_ngn: number | null;
}

export interface AdminThreadRow {
  id: string;
  alias: string;
  status: string;
  paused: boolean;
  best_offer_ngn: number | null;
}

export interface AdminThread {
  id: string;
  alias: string;
  status: string;
  paused: boolean;
  listing_id: string;
  rounds: number;
  hostile_count: number;
  simulated: boolean;
  buyer: { id: string; first_name: string | null; lang: string; state: string | null; blocked: boolean };
  messages: {
    id: string;
    dir: "in" | "out";
    modality: string;
    lang: string | null;
    text: string | null;
    tonemarked: string | null;
    gloss: string | null;
    intent: string | null;
    act: string | null;
    has_audio: boolean;
    simulated: boolean;
    at: string;
  }[];
  offers: { id: string; by: string; amount_ngn: number; unit: string | null; converted_from: string | null; at: string }[];
  events: { id: number; node: string; decision: unknown; cost_usd: number | null; text: string; at: string }[];
}

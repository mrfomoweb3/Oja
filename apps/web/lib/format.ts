import type { Lang } from "./types";

export const naira = (n: number | null | undefined) => (n == null ? "—" : `₦${n.toLocaleString("en-NG")}`);

export const LANG_NAME: Record<Lang, string> = {
  yo: "Yorùbá",
  ha: "Hausa",
  ig: "Igbo",
  pcm: "Pidgin",
  en: "English",
};

export const langCode = (l: string | null | undefined) => (l ? l.toUpperCase() : "··");

export const pct = (p: number | null | undefined) => (p == null ? "" : `${p > 0 ? "+" : ""}${p.toFixed(1).replace(/\.0$/, "")}%`);

export function clock(seconds: number) {
  const s = Math.max(0, Math.round(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  const mm = String(m).padStart(2, "0");
  const ss = String(r).padStart(2, "0");
  return h ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

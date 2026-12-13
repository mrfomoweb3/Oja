"use client";

import { useEffect, useRef, useState } from "react";
import type { BoardThread } from "@/lib/types";
import { LANG_NAME, langCode, naira } from "@/lib/format";

const STATUS_TEXT: Record<string, (t: BoardThread) => string> = {
  invited: () => "Asked for their price",
  engaged: () => "Talking",
  offer_made: () => "Made an offer",
  countered: (t) => `We asked ${naira(t.our_ask_ngn)}`,
  best: () => "Leading offer",
  confirming: () => "Confirming the deal",
  won: () => "Won the lot",
  released: () => "Released with thanks",
  declined: () => "Said stop · opted out",
  timeout: () => "Did not confirm in time",
  paused: () => "Paused by an admin",
};

const LEAD = new Set(["best", "confirming"]);
const OUT = new Set(["released", "declined", "timeout"]);

/** One buyer's negotiation. The lead wears the lime marker; the winner's card turns deep green. */
export function BuyerCard({ t, floor, unitOne }: { t: BoardThread; floor: number | null; unitOne: string }) {
  const won = t.status === "won";
  const lead = LEAD.has(t.status);
  const out = OUT.has(t.status);
  const lines = t.messages.slice(-4);
  const trail = t.trail.slice(-3);
  const above = floor != null && t.best_offer_ngn != null ? t.best_offer_ngn >= floor : null;
  const lang = t.lang ? LANG_NAME[t.lang] : "";
  const status = STATUS_TEXT[t.status]?.(t) ?? t.status;
  // Fade the top edge only when older messages are actually cut off.
  const listRef = useRef<HTMLOListElement>(null);
  const [overflow, setOverflow] = useState(false);
  useEffect(() => {
    const el = listRef.current;
    if (!el) return;
    // The list is bottom-aligned, so overflow spills upward (scrollHeight doesn't see it): compare edges.
    const check = () => {
      const first = Array.from(el.children).find((c) => (c as HTMLElement).offsetParent !== null);
      setOverflow(!!first && first.getBoundingClientRect().top < el.getBoundingClientRect().top - 1);
    };
    check();
    const ro = new ResizeObserver(check);
    ro.observe(el);
    return () => ro.disconnect();
  }, [lines.length, t.messages.length]);

  const mute = won ? "text-white/75" : "text-ink-mute";
  const faint = won ? "text-white/70" : "text-ink-faint";

  return (
    <article
      aria-label={`${t.alias}, ${lang}${t.best_offer_ngn ? `, best offer ${naira(t.best_offer_ngn)}` : ""}, ${status}`}
      className={`relative flex min-w-0 sm:h-[var(--roll-h)] flex-col rounded-[22px] p-4 transition-[background-color,box-shadow] duration-700 ${
        won
          ? "bg-leaf text-white shadow-[var(--shadow-float)]"
          : out
            ? "bg-surface-2"
            : lead
              ? "bg-surface ring-lime-2 shadow-[var(--shadow-float)] ring-2"
              : "bg-surface shadow-[var(--shadow-card)]"
      }`}
    >
      <header className="flex items-center justify-between gap-2">
        <h3 className="truncate text-[15px] font-semibold tracking-[-0.01em]">{t.alias}</h3>
        {lead || won ? (
          <span className="bg-lime text-lime-ink shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold">{won ? "Winner" : "Leading"}</span>
        ) : (
          <span className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${out ? "bg-surface" : "bg-surface-2"}`} title={lang}>
            {langCode(t.lang)}
          </span>
        )}
      </header>
      <p className={`mt-0.5 truncate text-[12px] ${mute}`}>
        {lang}
        {t.state ? ` · ${t.state}` : ""}
        {t.simulated ? " · simulated" : ""}
      </p>

      <ol
        ref={listRef}
        className={`mt-3 flex min-h-0 flex-1 flex-col justify-end gap-2.5 overflow-hidden ${overflow ? "[mask-image:linear-gradient(to_bottom,transparent,black_2.5rem)]" : ""} [&>li:nth-last-child(n+3)]:hidden sm:[&>li:nth-last-child(n+3)]:block`}
        aria-label="Latest messages"
      >
        {lines.map((m, i) => (
          <li key={`${m.at}-${i}`} className="msg-in min-w-0">
            <p className={`text-[11px] font-medium ${faint}`}>
              {m.dir === "out" ? "Ọjà" : t.alias}
              {m.voice ? " · voice" : ""}
            </p>
            <p
              lang={m.lang ?? undefined}
              className={`mt-0.5 rounded-xl px-2.5 py-1.5 text-[13px] leading-snug [overflow-wrap:anywhere] ${
                won ? "bg-white/10" : m.dir === "out" ? (out ? "bg-surface" : "bg-surface-2") : out ? "bg-surface/60" : "border-line border"
              }`}
            >
              {m.text}
            </p>
            {m.gloss && m.lang !== "en" && (
              <p lang="en" className={`mt-0.5 px-2.5 text-[11.5px] leading-snug italic ${mute}`}>
                {m.gloss}
              </p>
            )}
          </li>
        ))}
      </ol>

      <div className="mt-3">
        {trail.length > 1 && (
          <p className={`num mb-1.5 text-[11.5px] leading-snug ${mute}`} aria-label="Offer trail">
            {trail.map((a, i) => (
              <span key={i} className="whitespace-nowrap">
                {i > 0 && " › "}
                {naira(a)}
              </span>
            ))}
          </p>
        )}
        <div className={`flex items-center gap-2 ${won ? "text-white/55" : "text-ink/35"}`} aria-hidden>
          <div className="rule-dashed flex-1" />
          <span className={`num text-[11px] font-medium ${won ? "text-white/85" : "text-ink-mute"}`}>floor {naira(floor)}</span>
        </div>
        <p
          key={t.best_offer_ngn ?? "none"}
          className={`num figure-in mt-1.5 text-[clamp(1.6rem,2.3vw,2.2rem)] leading-none font-semibold tracking-[-0.03em] ${
            won ? "text-lime" : lead ? "text-leaf" : t.best_offer_ngn && above !== false ? "text-ink" : "text-ink-faint"
          }`}
        >
          {t.best_offer_ngn ? naira(t.best_offer_ngn) : "₦ –"}
        </p>
        <p className={`mt-1 flex items-center gap-1.5 text-[11.5px] ${mute}`}>
          {t.best_offer_ngn ? `a ${unitOne}` : "no offer yet"}
          {above === false && !won && <span className="bg-surface-3 text-ink rounded-full px-1.5 py-px text-[10.5px] font-semibold">below floor</span>}
        </p>
        <p
          className={`mt-2.5 border-t pt-2 text-[12px] font-medium ${
            won ? "border-white/25 text-white" : lead ? "border-line text-leaf" : out ? "border-line-strong/60 text-ink-mute" : "border-line text-ink-mute"
          }`}
        >
          {status}
        </p>
      </div>
    </article>
  );
}

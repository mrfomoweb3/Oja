"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Pause, Play, ShieldAlert } from "lucide-react";
import type { Board, TimelineItem } from "@/lib/types";
import { LANG_NAME, clock, langCode, naira, pct } from "@/lib/format";
import { Chip, Wordmark } from "@/components/site/Brand";
import { BuyerCard } from "./BuyerCard";

export interface BoardProps {
  board: Board;
  /** seconds left before the deadline; null when closed or unknown */
  remaining: number | null;
  audioUrl?: string | null;
  dealSheetUrl?: string | null;
  status?: React.ReactNode; // connection or replay controls
  compact?: boolean; // embedded on the landing page
}

const CLOSED = new Set(["closed_won", "closed_no_deal", "cancelled"]);

export function LiveBoard({ board, remaining, audioUrl, dealSheetUrl, status, compact }: BoardProps) {
  const { listing, threads, best, deal } = board;
  const qty = listing.quantity ?? 0;
  const lot = `${qty % 1 === 0 ? qty : qty.toFixed(1)} ${listing.unit.en} of ${listing.commodity.en}`;
  const closed = CLOSED.has(listing.status);

  return (
    <div className={`flex flex-col ${compact ? "gap-4" : "mx-auto min-h-dvh max-w-[96rem] gap-4 px-3 py-3 sm:px-5 sm:py-4 lg:px-8"}`}>
      <Header board={board} lot={lot} remaining={remaining} closed={closed} audioUrl={audioUrl} status={status} compact={compact} />
      <Ribbon board={board} />
      <div className={`grid gap-4 ${compact ? "" : "lg:grid-cols-[minmax(0,1fr)_19rem]"}`}>
        <section aria-label="Negotiations, one per buyer" className="relative">
          {/* Three readable columns on a laptop or projector: six buyers make two even rows. */}
          <div
            className={`grid gap-3 ${
              compact
                ? "[--roll-h:25.5rem] [grid-template-columns:repeat(auto-fill,minmax(15.5rem,1fr))]"
                : "[--roll-h:24rem] sm:grid-cols-2 xl:grid-cols-3"
            }`}
          >
            {threads.map((t) => (
              <BuyerCard key={t.id} t={t} floor={listing.floor_ngn} unitOne={listing.unit.one_en} />
            ))}
            {threads.length === 0 && (
              <p className="text-ink-mute bg-surface col-span-full rounded-[22px] py-16 text-center">
                No buyers yet. Ọjà is matching buyers who trade {listing.commodity.en} in {listing.state ?? "this state"}.
              </p>
            )}
          </div>
          {deal && compact && (
            <div className="mt-6 max-w-sm">
              <DealSlip board={board} url={dealSheetUrl} />
            </div>
          )}
        </section>
        {!compact &&
          (deal ? (
            <DealSlip board={board} url={dealSheetUrl} timeline={board.timeline} activatedAt={listing.activated_at} />
          ) : (
            <DecisionTape items={board.timeline} activatedAt={listing.activated_at} />
          ))}
      </div>
      {!compact && (
        <footer className="text-ink-mute flex flex-wrap gap-x-6 gap-y-1 px-1 pb-2 text-[12px]">
          <span>Buyers are anonymised: no names or phone numbers leave the chat.</span>
          <span>Every price is checked in code: never below the floor, never an invented offer.</span>
          <span>Ọjà never handles money.</span>
        </footer>
      )}
      {closed && best === null && !deal && listing.status === "closed_no_deal" && (
        <p className="sr-only" role="status">
          No offer reached the floor. The farmer is choosing what to do next.
        </p>
      )}
    </div>
  );
}

function Header({
  board,
  lot,
  remaining,
  closed,
  audioUrl,
  status,
  compact,
}: {
  board: Board;
  lot: string;
  remaining: number | null;
  closed: boolean;
  audioUrl?: string | null;
  status?: React.ReactNode;
  compact?: boolean;
}) {
  const { listing } = board;
  const src = listing.source;
  const owner = listing.owner.first_name;
  return (
    <header className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {compact ? (
          <span className="text-ink-mute text-[13px] font-medium">Live market</span>
        ) : (
          <Link href="/" aria-label="Ọjà home">
            <Wordmark size={32} label="live market" />
          </Link>
        )}
        <div className="flex flex-wrap items-center gap-2.5">
          {board.simulated && <Chip tone="alert">Simulated · demo buyers, not real trades</Chip>}
          {status}
        </div>
      </div>

      <div className={`card flex flex-wrap items-start justify-between gap-x-8 gap-y-4 ${compact ? "p-4" : "p-4 sm:p-5"}`}>
        <div className="flex min-w-0 basis-full flex-col gap-3.5 sm:basis-0 sm:flex-1">
          <div>
            <h1
              className={`${compact ? "text-[1.75rem]" : "text-[clamp(1.9rem,3.2vw,2.75rem)]"} leading-[1.04] font-semibold tracking-[-0.03em] text-balance`}
            >
              {lot}
              {listing.location ? <span className="accent text-ink-mute block text-[0.92em]">in {listing.location}</span> : null}
            </h1>
            <p className="text-ink-mute mt-2 text-[14.5px]">
              <span className="text-ink num font-semibold">Floor {naira(listing.floor_ngn)}</span> a {listing.unit.one_en}
              {listing.opening_ask_ngn ? <> · opening ask <span className="num">{naira(listing.opening_ask_ngn)}</span></> : null}
              {owner ? <> · {owner}&rsquo;s lot</> : null}
              {listing.commodity.local && listing.owner.lang !== "en" ? (
                <>
                  {" "}
                  · <span lang={listing.owner.lang}>{listing.commodity.local}</span>
                </>
              ) : null}
            </p>
          </div>
          {src && !compact && (
            <div className="bg-surface-2 flex max-w-4xl items-start gap-3.5 rounded-2xl p-3 sm:p-3.5">
              <VoiceButton url={audioUrl ?? null} hasAudio={src.has_audio} />
              <div className="min-w-0">
                <p className="text-ink-mute text-[12px] font-medium">
                  {owner ?? "The farmer"}&rsquo;s {src.has_audio ? "voice note" : "message"} ·{" "}
                  {src.lang ? (LANG_NAME[src.lang as keyof typeof LANG_NAME] ?? langCode(src.lang)) : ""}
                </p>
                <p lang={src.lang ?? undefined} className="mt-1 text-[16px] leading-snug">
                  {src.text}
                </p>
                {src.gloss && src.lang !== "en" && (
                  <p lang="en" className="text-ink-mute mt-1 text-[14px] leading-snug italic">
                    {src.gloss}
                  </p>
                )}
              </div>
            </div>
          )}
        </div>
        <Stub remaining={remaining} closed={closed} status={listing.status} board={board} compact={compact} />
      </div>
    </header>
  );
}

function VoiceButton({ url, hasAudio }: { url: string | null; hasAudio: boolean }) {
  const ref = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  if (!hasAudio || !url) return null;
  return (
    <>
      <button
        type="button"
        onClick={() => (playing ? ref.current?.pause() : ref.current?.play())}
        aria-label={playing ? "Pause the farmer's voice note" : "Play the farmer's voice note"}
        className="bg-lime text-lime-ink hover:bg-lime-2 grid size-11 shrink-0 place-items-center rounded-full transition-colors"
      >
        {playing ? <Pause size={18} /> : <Play size={18} className="translate-x-px" />}
      </button>
      <audio ref={ref} src={url} preload="none" onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} />
    </>
  );
}

function Stub({
  remaining,
  closed,
  status,
  board,
  compact,
}: {
  remaining: number | null;
  closed: boolean;
  status: string;
  board: Board;
  compact?: boolean;
}) {
  // Always a value, never a glyph: the clock while open, then the price that decided it.
  const won = status === "closed_won" && board.deal;
  // Once sold, the price lives on the winner's card and the Deal Sheet; this slot just says the market is over.
  const [label, value] = won
    ? ["Market", "Closed"]
    : status === "closing" && board.best
      ? ["Confirming", naira(board.best.amount_ngn)]
      : closed
        ? [{ closed_no_deal: "No deal yet", cancelled: "Cancelled" }[status] ?? "Closed", clock(0)]
        : ["Closes in", remaining == null ? "–:–" : clock(remaining)];
  return (
    <div
      className={`flex shrink-0 flex-col self-start rounded-2xl ${compact ? "w-44 p-3.5" : "w-52 p-4"} bg-surface-2`}
      role="timer"
      aria-live="off"
    >
      <p className="text-ink-mute text-[12.5px] font-medium">{label}</p>
      <p className={`num mt-2 ${compact ? "text-[1.9rem]" : "text-[2.4rem]"} leading-none font-semibold tracking-[-0.03em]`}>
        {value}
      </p>
    </div>
  );
}

function Ribbon({ board }: { board: Board }) {
  const { best, deal, listing } = board;
  const live = threadsTalking(board);
  return (
    <div className="bg-surface border-line flex flex-wrap items-center gap-x-5 gap-y-1 rounded-2xl border px-4 py-2.5" role="status" aria-live="polite">
      <span aria-hidden className={`size-2 shrink-0 rounded-full ${deal || best ? "bg-lime-2" : "bg-line-strong"}`} />
      {deal ? (
        <>
          <span className="text-[15px] font-semibold">
            Sold to {deal.alias} at <span className="num text-leaf">{naira(deal.price_ngn)}</span> a {listing.unit.one_en}
          </span>
          <span className="text-ink-mute num text-[13px]">total {naira(deal.total_ngn)}</span>
          {deal.vs_floor_pct != null && <span className="text-ink-mute text-[13px]">{pct(deal.vs_floor_pct)} above the floor</span>}
          {deal.uplift_pct != null && <span className="text-ink-mute text-[13px]">{pct(deal.uplift_pct)} on the first offer</span>}
        </>
      ) : best ? (
        <>
          <span className="text-[15px] font-semibold">
            Leading: {best.alias} at <span className="num text-leaf">{naira(best.amount_ngn)}</span>
          </span>
          {best.vs_floor_pct != null && (
            <span className="text-ink-mute text-[13px]">
              {best.vs_floor_pct >= 0 ? `${pct(best.vs_floor_pct)} above the floor` : `${pct(best.vs_floor_pct)} below the floor`}
            </span>
          )}
          {best.uplift_pct != null && best.first_offer_ngn != null && (
            <span className="text-ink-mute text-[13px]">
              {pct(best.uplift_pct)} on the first offer ({naira(best.first_offer_ngn)})
            </span>
          )}
          <span className="text-ink-mute text-[13px]">{live}</span>
        </>
      ) : (
        <span className="text-ink-mute text-[14px]">Waiting for the first offer · {live}</span>
      )}
    </div>
  );
}

function threadsTalking(board: Board) {
  const langs = new Set(board.threads.map((t) => t.lang).filter(Boolean));
  const n = board.threads.length;
  return `${n} buyer${n === 1 ? "" : "s"} in ${langs.size} language${langs.size === 1 ? "" : "s"}`;
}

function DecisionTape({ items, activatedAt }: { items: TimelineItem[]; activatedAt: string | null }) {
  const ref = useRef<HTMLOListElement>(null);
  const start = activatedAt ? Date.parse(activatedAt) : null;
  const span = items.length > 1 ? Date.parse(items[items.length - 1].at) - Date.parse(items[0].at) : 0;
  const showTimes = start != null && span > 5000;
  useEffect(() => {
    const el = ref.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }, [items.length]);
  return (
    <aside
      aria-label="Decisions"
      className="card flex h-[clamp(24rem,calc(100dvh-24.5rem),34rem)] min-w-0 flex-col p-4 lg:sticky lg:top-4 lg:self-start lg:h-[min(calc(100dvh-2rem),48.75rem)]"
    >
      <h2 className="text-[16px] font-semibold tracking-[-0.01em]">Every decision</h2>
      <p className="text-ink-mute mt-0.5 text-[12.5px]">What the agent did, and why.</p>
      <ol ref={ref} className="border-line mt-3 flex min-h-0 flex-1 flex-col gap-2.5 overflow-y-auto border-t pt-3 pr-1" aria-live="polite">
        {items.map((e) => {
          const guard = e.node === "guard_blocked";
          const closed = e.node === "deal_closed";
          return (
            <li key={e.id} className="msg-in flex gap-2.5 text-[12.5px] leading-snug">
              {showTimes ? (
                <span className="num text-ink-faint w-9 shrink-0 pt-px text-[11.5px]">{clock((Date.parse(e.at) - (start ?? 0)) / 1000)}</span>
              ) : (
                <span aria-hidden className={`mt-1.5 size-1.5 shrink-0 rounded-full ${guard ? "bg-alert" : closed ? "bg-lime-2" : "bg-line-strong"}`} />
              )}
              <span className={`min-w-0 ${guard ? "bg-alert-soft text-alert -my-0.5 rounded-lg px-2 py-0.5 font-medium" : closed ? "text-leaf font-semibold" : ""}`}>
                {guard && <ShieldAlert size={12} className="mr-1 inline align-[-1px]" />}
                {e.text}
              </span>
            </li>
          );
        })}
      </ol>
    </aside>
  );
}

function DealSlip({
  board,
  url,
  timeline,
  activatedAt,
}: {
  board: Board;
  url?: string | null;
  timeline?: TimelineItem[];
  activatedAt?: string | null;
}) {
  const [showTape, setShowTape] = useState(false);
  const deal = board.deal!;
  const { listing } = board;
  if (showTape && timeline) {
    return (
      <div className="flex flex-col gap-2">
        <DecisionTape items={timeline} activatedAt={activatedAt ?? null} />
        <button type="button" onClick={() => setShowTape(false)} className="text-ink-mute hover:text-ink self-start px-1 text-[13px] underline">
          Back to the Deal Sheet
        </button>
      </div>
    );
  }
  return (
    <aside aria-label="Deal Sheet" className="card rise-in flex min-w-0 flex-col self-start p-5 lg:sticky lg:top-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-[16px] font-semibold tracking-[-0.01em]">Deal Sheet</h2>
        {board.simulated && <Chip tone="alert">Simulated</Chip>}
      </div>
      <dl className="border-line mt-3 flex flex-col gap-1.5 border-t pt-3 text-[13.5px]">
        <SlipRow k="Produce" v={listing.commodity.en} />
        <SlipRow k="Quantity" v={`${deal.quantity} ${listing.unit.en}`} />
        <SlipRow k="Buyer" v={deal.alias ?? "—"} />
        {listing.location && <SlipRow k="Pickup" v={listing.location} />}
      </dl>
      <div className="bg-leaf mt-4 rounded-2xl p-4 text-white">
        <p className="text-[12.5px] text-white/80">Price, a {listing.unit.one_en}</p>
        <p className="num text-lime mt-1 text-[2.4rem] leading-none font-semibold tracking-[-0.03em]">{naira(deal.price_ngn)}</p>
      </div>
      <dl className="mt-3 flex flex-col gap-1.5 text-[13.5px]">
        <SlipRow k="Total" v={naira(deal.total_ngn)} strong />
        {deal.vs_floor_pct != null && <SlipRow k="Above floor" v={pct(deal.vs_floor_pct)} />}
        {deal.uplift_pct != null && <SlipRow k="On first offer" v={pct(deal.uplift_pct)} />}
      </dl>
      <p className="text-ink-mute mt-3 text-[12.5px] leading-snug">
        Sent to the farmer and the buyer in their own languages. The buyer pays at pickup; Ọjà never handles money.
      </p>
      {url && (
        <a href={url} target="_blank" rel="noreferrer" className="group bg-surface-2 mt-3 flex items-center gap-3 rounded-2xl p-2.5">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={url} alt="" className="border-line h-16 w-12 shrink-0 rounded-md border object-cover object-top" />
          <span className="text-ink text-[13px] font-medium group-hover:underline">Open the sheet sent to the farmer</span>
        </a>
      )}
      {timeline && (
        <button type="button" onClick={() => setShowTape(true)} className="text-ink-mute hover:text-ink mt-3 self-start text-[13px] underline">
          Show every decision
        </button>
      )}
    </aside>
  );
}

function SlipRow({ k, v, strong }: { k: string; v: string; strong?: boolean }) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-ink-mute">{k}</dt>
      <dd className={`num text-right ${strong ? "font-semibold" : ""}`}>{v}</dd>
    </div>
  );
}

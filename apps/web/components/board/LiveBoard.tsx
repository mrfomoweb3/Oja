"use client";

import { useEffect, useRef, useState } from "react";
import { Pause, Play, ShieldAlert } from "lucide-react";
import type { Board, TimelineItem } from "@/lib/types";
import { LANG_NAME, clock, langCode, naira, pct } from "@/lib/format";
import { Roll } from "./Roll";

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
    <div className={`flex flex-col ${compact ? "gap-4" : "min-h-dvh gap-5 px-5 py-4 lg:px-8"}`}>
      <Header board={board} lot={lot} remaining={remaining} closed={closed} audioUrl={audioUrl} status={status} compact={compact} />
      <Ribbon board={board} />
      <div className={`grid gap-5 ${compact ? "" : "lg:grid-cols-[minmax(0,1fr)_17rem]"}`}>
        <section aria-label="Negotiations, one per buyer" className="relative">
          <div
            className="grid gap-x-3.5 gap-y-6"
            style={{
              gridTemplateColumns: `repeat(auto-fill, minmax(${compact ? "9.5rem" : "9.75rem"}, 1fr))`,
              ["--roll-h" as string]: compact ? "23rem" : "clamp(25rem, calc(100dvh - 22rem), 34rem)",
            }}
          >
            {threads.map((t) => (
              <Roll key={t.id} t={t} floor={listing.floor_ngn} unitOne={listing.unit.one_en} ownerLang={listing.owner.lang} />
            ))}
            {threads.length === 0 && (
              <p className="text-counter-mute col-span-full py-16 text-center">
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
        <footer className="text-counter-mute flex flex-wrap gap-x-6 gap-y-1 pb-2 text-[12px]">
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
    <header className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="flex items-baseline gap-2.5">
          <span className="text-[22px] font-extrabold tracking-tight">Ọjà</span>
          <span className="text-counter-mute text-[13px]">live market</span>
        </p>
        <div className="flex flex-wrap items-center gap-3">
          {board.simulated && (
            <span className="border-alert bg-alert/15 print rounded-[3px] border px-2 py-0.5 text-[11.5px] font-bold tracking-wide text-[#ffb4ab] uppercase">
              Simulated · demo buyers, not real trades
            </span>
          )}
          {status}
        </div>
      </div>

      <div className="flex flex-wrap items-stretch justify-between gap-x-8 gap-y-4">
        <div className="min-w-0 basis-full sm:basis-0 sm:flex-1">
          <h1 className={`${compact ? "text-3xl" : "text-[clamp(2.25rem,4.2vw,3.5rem)]"} leading-[1.02] font-bold tracking-[-0.03em] text-balance`}>
            {lot}
            {listing.location ? <span className="text-counter-mute font-semibold"> · {listing.location}</span> : null}
          </h1>
          <p className="text-counter-mute mt-2 text-[15px]">
            <span className="text-counter-ink font-semibold">Floor {naira(listing.floor_ngn)}</span> a {listing.unit.one_en}
            {listing.opening_ask_ngn ? <> · opening ask {naira(listing.opening_ask_ngn)}</> : null}
            {owner ? <> · {owner}&rsquo;s lot</> : null}
            {listing.commodity.local && listing.owner.lang !== "en" ? (
              <>
                {" "}
                · <span lang={listing.owner.lang}>{listing.commodity.local}</span>
              </>
            ) : null}
          </p>
        </div>
        <Stub remaining={remaining} closed={closed} status={listing.status} board={board} />
      </div>

      {src && !compact && (
        <div className="bg-counter-2 border-counter-line flex max-w-5xl items-start gap-4 rounded-md border px-4 py-3">
          <VoiceButton url={audioUrl ?? null} hasAudio={src.has_audio} />
          <div className="min-w-0">
            <p className="text-counter-mute print text-[11px] font-bold tracking-wide uppercase">
              {owner ?? "The farmer"}&rsquo;s {src.has_audio ? "voice note" : "message"} · {src.lang ? LANG_NAME[src.lang as keyof typeof LANG_NAME] ?? langCode(src.lang) : ""}
            </p>
            <p lang={src.lang ?? undefined} className="mt-1 text-[16px] leading-snug">
              {src.text}
            </p>
            {src.gloss && src.lang !== "en" && (
              <p lang="en" className="text-counter-mute mt-1 text-[14px] leading-snug italic">
                {src.gloss}
              </p>
            )}
          </div>
        </div>
      )}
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
        className="bg-lead hover:bg-lead-2 grid size-11 shrink-0 place-items-center rounded-full text-white transition-colors"
      >
        {playing ? <Pause size={18} /> : <Play size={18} className="translate-x-px" />}
      </button>
      <audio ref={ref} src={url} preload="none" onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} />
    </>
  );
}

function Stub({ remaining, closed, status, board }: { remaining: number | null; closed: boolean; status: string; board: Board }) {
  // Always a printed value, never a glyph: the clock while open, then the price that decided it.
  const unit = board.listing.unit.one_en;
  const [label, value] =
    status === "closed_won" && board.deal
      ? [`Sold, a ${unit}`, naira(board.deal.price_ngn)]
      : status === "closing" && board.best
        ? ["Confirming", naira(board.best.amount_ngn)]
        : closed
          ? [{ closed_no_deal: "No deal yet", cancelled: "Cancelled" }[status] ?? "Closed", clock(0)]
          : ["Closes in", remaining == null ? "··:··" : clock(remaining)];
  return (
    <div className="paper torn-bottom w-48 shrink-0 self-start rounded-t-[3px] px-4 pt-2.5" role="timer" aria-live="off">
      <p className="print text-ink-mute text-[11px] font-bold tracking-wide uppercase">{label}</p>
      <p className={`print mt-0.5 text-[2rem] leading-none font-bold tracking-tight ${status === "closed_won" ? "text-lead" : ""}`}>{value}</p>
    </div>
  );
}

function Ribbon({ board }: { board: Board }) {
  const { best, deal, listing } = board;
  const live = threadsTalking(board);
  return (
    <div
      className="border-counter-line bg-counter-2 -mx-5 flex flex-wrap items-baseline gap-x-6 gap-y-1 border-y px-5 py-2.5 lg:-mx-8 lg:px-8"
      role="status"
      aria-live="polite"
    >
      {deal ? (
        <>
          <span className="text-[15px] font-semibold">
            Sold to {deal.alias} at <span className="print text-[#8fd6b0]">{naira(deal.price_ngn)}</span> a {listing.unit.one_en}
          </span>
          <span className="text-counter-mute print text-[13px]">total {naira(deal.total_ngn)}</span>
          {deal.vs_floor_pct != null && <span className="text-counter-mute text-[13px]">{pct(deal.vs_floor_pct)} above the floor</span>}
          {deal.uplift_pct != null && <span className="text-counter-mute text-[13px]">{pct(deal.uplift_pct)} on the first offer</span>}
        </>
      ) : best ? (
        <>
          <span className="text-[15px] font-semibold">
            Leading: {best.alias} at <span className="print text-[#8fd6b0]">{naira(best.amount_ngn)}</span>
          </span>
          {best.vs_floor_pct != null && (
            <span className="text-counter-mute text-[13px]">
              {best.vs_floor_pct >= 0 ? `${pct(best.vs_floor_pct)} above the floor` : `${pct(best.vs_floor_pct)} below the floor`}
            </span>
          )}
          {best.uplift_pct != null && best.first_offer_ngn != null && (
            <span className="text-counter-mute text-[13px]">
              {pct(best.uplift_pct)} on the first offer ({naira(best.first_offer_ngn)})
            </span>
          )}
          <span className="text-counter-mute text-[13px]">{live}</span>
        </>
      ) : (
        <span className="text-counter-mute text-[14px]">Waiting for the first offer · {live}</span>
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
    <aside aria-label="Decision tape" className="flex min-w-0 flex-col">
      <div className="roller mx-[-5px] h-3 rounded-full" aria-hidden />
      <div className="paper torn-bottom flex h-[clamp(25rem,calc(100dvh-22rem),34rem)] flex-col px-3.5 pt-3">
        <h2 className="print text-[12px] font-bold tracking-wide uppercase">Decision tape</h2>
        <p className="text-ink-mute mt-0.5 text-[11.5px]">Every move the agent made, and why.</p>
        <div className="rule-dashed text-ink/35 mt-2" aria-hidden />
        <ol ref={ref} className="mt-2 flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto pr-1" aria-live="polite">
          {items.map((e) => {
            const tone =
              e.node === "guard_blocked" ? "text-alert font-bold" : e.node === "deal_closed" ? "text-lead font-bold" : e.node === "stop" ? "text-ink" : "text-ink";
            return (
              <li key={e.id} className="feed-in flex gap-2 text-[12px] leading-snug">
                {showTimes && <span className="print text-ink-faint w-9 shrink-0 text-[11px]">{clock((Date.parse(e.at) - (start ?? 0)) / 1000)}</span>}
                <span className={`min-w-0 ${tone}`}>
                  {e.node === "guard_blocked" && <ShieldAlert size={12} className="mr-1 inline align-[-1px]" />}
                  {e.text}
                </span>
              </li>
            );
          })}
        </ol>
      </div>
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
        <button type="button" onClick={() => setShowTape(false)} className="text-counter-mute hover:text-counter-ink self-start text-[13px] underline">
          Back to the Deal Sheet
        </button>
      </div>
    );
  }
  return (
    <aside aria-label="Deal Sheet" className="rise-in flex min-w-0 flex-col">
      <div className="roller mx-[-5px] h-3 rounded-full" aria-hidden />
      <div className="paper torn-bottom flex flex-col px-4 pt-3 pb-8">
        <h2 className="print text-[12px] font-bold tracking-wide uppercase">Deal Sheet</h2>
        {board.simulated && <p className="print text-alert mt-1 text-[11.5px] font-bold uppercase">Simulated · not a real trade</p>}
        <div className="rule-dashed text-ink/35 my-2.5" aria-hidden />
        <dl className="print flex flex-col gap-1.5 text-[13.5px]">
          <SlipRow k="Produce" v={listing.commodity.en} />
          <SlipRow k="Quantity" v={`${deal.quantity} ${listing.unit.en}`} />
          <SlipRow k="Buyer" v={deal.alias ?? "—"} />
          {listing.location && <SlipRow k="Pickup" v={listing.location} />}
        </dl>
        <div className="rule-dashed text-ink/35 my-2.5" aria-hidden />
        <p className="print text-ink-mute text-[11px] font-bold tracking-wide uppercase">Price, a {listing.unit.one_en}</p>
        <p className="print text-lead mt-1 text-[2.4rem] leading-none font-bold tracking-tight">{naira(deal.price_ngn)}</p>
        <dl className="print mt-2.5 flex flex-col gap-1.5 text-[13.5px]">
          <SlipRow k="Total" v={naira(deal.total_ngn)} strong />
          {deal.vs_floor_pct != null && <SlipRow k="Above floor" v={pct(deal.vs_floor_pct)} />}
          {deal.uplift_pct != null && <SlipRow k="On first offer" v={pct(deal.uplift_pct)} />}
        </dl>
        <p className="text-ink-mute mt-3 text-[12px] leading-snug">
          Sent to the farmer and the buyer in their own languages. The buyer pays at pickup; Ọjà never handles money.
        </p>
        {url && (
          <a href={url} target="_blank" rel="noreferrer" className="group mt-3 flex items-center gap-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={url} alt="" className="border-paper-shade h-16 w-12 shrink-0 border object-cover object-top" />
            <span className="text-ink text-[12.5px] font-semibold group-hover:underline">Open the sheet sent to the farmer</span>
          </a>
        )}
        {timeline && (
          <button type="button" onClick={() => setShowTape(true)} className="text-ink-mute hover:text-ink mt-3 self-start text-[12.5px] underline">
            Show the decision tape
          </button>
        )}
      </div>
    </aside>
  );
}

function SlipRow({ k, v, strong }: { k: string; v: string; strong?: boolean }) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-ink-mute">{k}</dt>
      <dd className={`text-right ${strong ? "font-bold" : ""}`}>{v}</dd>
    </div>
  );
}

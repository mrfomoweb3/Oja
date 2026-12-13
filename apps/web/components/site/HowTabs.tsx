"use client";

import { useId, useState } from "react";
import Image from "next/image";
import { Handshake, Mic, MessagesSquare, Phone } from "lucide-react";
import { ReplayBoard } from "@/components/board/ReplayBoard";
import { LANG_NAME, naira, pct } from "@/lib/format";
import type { Board } from "@/lib/types";

const TABS = [
  { id: "speak", icon: Mic, title: "Speak", sub: "One voice note" },
  { id: "bargain", icon: MessagesSquare, title: "Bargain", sub: "Every buyer at once" },
  { id: "decide", icon: Handshake, title: "Decide", sub: "Yes or no" },
  { id: "meet", icon: Phone, title: "Meet", sub: "Numbers after both confirm" },
] as const;
type TabId = (typeof TABS)[number]["id"];

/** The four steps of a market as tabs; each panel shows the real recorded run, not a claim. */
export function HowTabs({ board }: { board: Board }) {
  const [tab, setTab] = useState<TabId>("bargain");
  const base = useId();
  const { listing, deal } = board;
  const src = listing.source;

  return (
    <div>
      <div role="tablist" aria-label="How a market runs" className="grid grid-cols-2 gap-2.5 lg:grid-cols-4">
        {TABS.map((t, i) => {
          const on = t.id === tab;
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              id={`${base}-tab-${t.id}`}
              role="tab"
              type="button"
              aria-selected={on}
              aria-controls={`${base}-panel`}
              tabIndex={on ? 0 : -1}
              onClick={() => setTab(t.id)}
              onKeyDown={(e) => {
                const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
                if (!d) return;
                const next = TABS[(i + d + TABS.length) % TABS.length].id;
                setTab(next);
                document.getElementById(`${base}-tab-${next}`)?.focus();
              }}
              className={`flex items-center gap-3 rounded-2xl border px-3 py-2.5 text-left transition-colors ${
                on ? "border-line bg-surface shadow-[var(--shadow-card)]" : "bg-surface-2 hover:bg-surface border-transparent"
              }`}
            >
              <span className={`grid size-9 shrink-0 place-items-center rounded-xl ${on ? "bg-lime text-lime-ink" : "bg-surface text-ink"}`}>
                <Icon size={17} strokeWidth={1.8} />
              </span>
              <span className="min-w-0">
                <span className="block text-[14.5px] font-semibold">{t.title}</span>
                <span className="text-ink-mute block truncate text-[12.5px]">{t.sub}</span>
              </span>
            </button>
          );
        })}
      </div>

      <div id={`${base}-panel`} role="tabpanel" aria-labelledby={`${base}-tab-${tab}`} className={`mt-4 overflow-hidden ${tab === "bargain" ? "bg-surface-3/70 rounded-[28px] p-2.5 sm:p-4" : "card p-4 sm:p-6"}`}>
        {tab === "speak" && src && (
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-center">
            <div>
              <p className="text-ink-mute text-[13px] font-medium">
                {listing.owner.first_name ?? "The farmer"}&rsquo;s voice note · {LANG_NAME[src.lang as keyof typeof LANG_NAME] ?? src.lang}
              </p>
              <p lang={src.lang ?? undefined} className="mt-3 text-[clamp(1.4rem,2.6vw,2rem)] leading-snug font-medium tracking-[-0.015em] text-balance">
                &ldquo;{src.text}&rdquo;
              </p>
              {src.gloss && (
                <p lang="en" className="accent text-ink-mute mt-3 text-[18px] leading-snug">
                  {src.gloss}
                </p>
              )}
            </div>
            <dl className="bg-surface-2 grid grid-cols-2 gap-x-4 gap-y-3 rounded-2xl p-4 text-[14px]">
              <Fact k="Produce" v={`${listing.commodity.en} (${listing.commodity.local ?? ""})`} />
              <Fact k="Quantity" v={`${listing.quantity} ${listing.unit.en}`} />
              <Fact k="Where" v={listing.location ?? "—"} />
              <Fact k="Lowest price" v={`${naira(listing.floor_ngn)} a ${listing.unit.one_en}`} />
              <p className="text-ink-mute col-span-2 text-[12.5px] leading-snug">
                Ọjà reads this back to the farmer before it starts. The lowest price is never told to any buyer.
              </p>
            </dl>
          </div>
        )}

        {tab === "bargain" && <ReplayBoard compact />}

        {tab === "decide" && deal && (
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_16rem] lg:items-center">
            <div>
              <p className="text-ink-mute text-[13px] font-medium">When time is up, the farmer hears</p>
              <p className="mt-3 text-[clamp(1.4rem,2.6vw,2rem)] leading-snug font-medium tracking-[-0.015em] text-balance">
                {deal.alias} offers <span className="num text-leaf font-semibold">{naira(deal.price_ngn)}</span> a {listing.unit.one_en}:{" "}
                <span className="num">{naira(deal.total_ngn)}</span> for all {deal.quantity} {listing.unit.en}.
              </p>
              <p className="accent text-ink-mute mt-3 text-[18px]">
                {pct(deal.vs_floor_pct)} above the floor, {pct(deal.uplift_pct)} on the first offer. Yes or no?
              </p>
              <p className="text-ink-mute mt-5 max-w-xl text-[14.5px] leading-relaxed">
                Nothing is sold until the farmer says yes. Then both sides get a Deal Sheet in their own language. The buyer pays the
                farmer at pickup; Ọjà never handles money.
              </p>
            </div>
            <a href="/demo/deal-sheet.png" target="_blank" rel="noreferrer" className="group block">
              <Image
                src="/demo/deal-sheet.png"
                alt="The Deal Sheet from the recorded run (simulated buyer)"
                width={1240}
                height={1754}
                sizes="(min-width: 1024px) 16rem, 90vw"
                className="border-line w-full rounded-2xl border shadow-[var(--shadow-card)] transition-transform group-hover:-translate-y-0.5"
              />
              <span className="text-ink-mute mt-2 block text-center text-[12.5px] group-hover:underline">Open the Deal Sheet</span>
            </a>
          </div>
        )}

        {tab === "meet" && (
          <div className="grid gap-6 lg:grid-cols-2">
            <div>
              <p className="text-[clamp(1.4rem,2.6vw,2rem)] leading-snug font-medium tracking-[-0.015em] text-balance">
                Phone numbers stay hidden until the farmer and the buyer both confirm.
              </p>
              <p className="text-ink-mute mt-3 max-w-xl text-[14.5px] leading-relaxed">
                Then Ọjà sends each one the other&rsquo;s number and the pickup details. If the buyer doesn&rsquo;t confirm in time, the next best
                offer gets the chance. The public board never shows a name or a number.
              </p>
            </div>
            <ol className="flex flex-col gap-2.5 text-[14.5px]">
              {["Farmer says yes", "Buyer confirms the price and pickup", "Both get the Deal Sheet and each other's number", "They meet; the buyer pays the farmer"].map(
                (s, i) => (
                  <li key={s} className="bg-surface-2 flex items-center gap-3 rounded-2xl px-4 py-3">
                    <span className={`num grid size-7 shrink-0 place-items-center rounded-full text-[13px] font-semibold ${i === 3 ? "bg-lime text-lime-ink" : "bg-surface"}`}>
                      {i + 1}
                    </span>
                    {s}
                  </li>
                ),
              )}
            </ol>
          </div>
        )}
      </div>
    </div>
  );
}

function Fact({ k, v }: { k: string; v: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-ink-mute text-[12px]">{k}</dt>
      <dd className="num font-semibold">{v}</dd>
    </div>
  );
}

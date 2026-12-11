import { readFile } from "node:fs/promises";
import path from "node:path";
import Link from "next/link";
import { ArrowRight, Send } from "lucide-react";
import { ReplayBoard } from "@/components/board/ReplayBoard";
import type { ReplayFrame } from "@/lib/useBoard";
import { LANG_NAME, naira, pct } from "@/lib/format";

const BOT = process.env.NEXT_PUBLIC_TELEGRAM_BOT;

async function lastFrame() {
  const raw = await readFile(path.join(process.cwd(), "public/demo/replay.json"), "utf8");
  const frames = (JSON.parse(raw) as { frames: ReplayFrame[] }).frames;
  // The engine's "first offer" (the uplift baseline) is reported on the ribbon while the market is open.
  const firstOffer = [...frames].reverse().find((f) => f.board.best)?.board.best?.first_offer_ngn ?? null;
  return { board: frames[frames.length - 1].board, firstOffer };
}

export default async function Home() {
  const { board: b, firstOffer } = await lastFrame();
  const { listing, deal } = b;
  const offers = b.threads.flatMap((t) => t.trail);
  const langs = new Set(b.threads.map((t) => t.lang).filter(Boolean));

  return (
    <main>
      <nav className="mx-auto flex max-w-6xl items-center justify-between px-5 py-5 lg:px-8">
        <span className="text-[24px] font-extrabold tracking-tight">Ọjà</span>
        <Link href="/live/demo" className="text-counter-mute hover:text-counter-ink inline-flex items-center gap-1.5 text-[14px]">
          Watch a market <ArrowRight size={15} />
        </Link>
      </nav>

      <section className="mx-auto grid max-w-6xl gap-12 px-5 pt-10 pb-20 lg:grid-cols-[minmax(0,1fr)_22rem] lg:px-8 lg:pt-16">
        <div>
          <h1 className="text-[clamp(2.6rem,6vw,4.75rem)] leading-[0.98] font-bold tracking-[-0.035em] text-balance">
            Send one voice note. Ọjà haggles with every buyer for you.
          </h1>
          <p className="text-counter-mute mt-6 max-w-xl text-[18px] leading-relaxed">
            A farmer says what they have and the lowest price they&rsquo;ll take, in Yorùbá, Hausa, Igbo, Pidgin or English. Ọjà
            messages buyers on Telegram in each buyer&rsquo;s own language, bargains with all of them at once, and brings back the
            best deal for a yes or no.
          </p>
          <div className="mt-9 flex flex-wrap items-center gap-3">
            {BOT ? (
              <a
                href={`https://t.me/${BOT}?start=farmer`}
                className="bg-lead hover:bg-lead-2 inline-flex items-center gap-2 rounded-[4px] px-5 py-3 text-[16px] font-semibold text-white transition-colors"
              >
                <Send size={17} /> Try it on Telegram
              </a>
            ) : null}
            <Link
              href="/live/demo"
              className={`inline-flex items-center gap-2 rounded-[4px] px-5 py-3 text-[16px] font-semibold transition-colors ${
                BOT ? "border-counter-line hover:bg-counter-2 border" : "bg-lead hover:bg-lead-2 text-white"
              }`}
            >
              Watch a recorded market <ArrowRight size={17} />
            </Link>
          </div>
        </div>

        {deal && (
          <figure aria-label="Result of the recorded market" className="self-start">
            <div className="roller mx-[-5px] h-3 rounded-full" aria-hidden />
            <div className="paper torn-bottom px-5 pt-4 pb-10">
              <p className="text-[17px] font-bold">
                {listing.quantity} {listing.unit.en} of {listing.commodity.en}
              </p>
              <div className="rule-dashed text-ink/35 my-3" aria-hidden />
              <dl className="print flex flex-col gap-1.5 text-[13.5px]">
                <Row k="Farmer's floor" v={`${naira(listing.floor_ngn)}`} />
                <Row k="Buyers" v={`${b.threads.length} simulated, ${langs.size} languages`} />
                <Row k="First offer" v={naira(firstOffer)} />
                <Row k="Offers received" v={String(offers.length)} />
              </dl>
              <div className="rule-dashed text-ink/35 my-3" aria-hidden />
              <p className="print text-ink-mute text-[11px] font-bold tracking-wide uppercase">Sold, a {listing.unit.one_en}</p>
              <p className="print text-lead mt-1 text-[2.6rem] leading-none font-bold tracking-tight">{naira(deal.price_ngn)}</p>
              <dl className="print mt-3 flex flex-col gap-1.5 text-[13.5px]">
                <Row k="Total" v={naira(deal.total_ngn)} />
                <Row k="Above the floor" v={pct(deal.vs_floor_pct)} />
                <Row k="On the first offer" v={pct(deal.uplift_pct)} />
              </dl>
              <figcaption className="text-ink-mute mt-4 text-[12px] leading-snug">
                From a real engine run with scripted buyers. Nobody was paid; Ọjà never handles money.
              </figcaption>
            </div>
          </figure>
        )}
      </section>

      <section aria-labelledby="board-h" className="border-counter-line border-y">
        <div className="mx-auto max-w-6xl px-5 py-14 lg:px-8">
          <h2 id="board-h" className="max-w-2xl text-[clamp(1.75rem,3vw,2.4rem)] leading-tight font-bold tracking-tight">
            Each buyer gets their own roll. The best offer is the only thing in green.
          </h2>
          <p className="text-counter-mute mt-3 max-w-2xl text-[16px]">
            This is the board the farmer can share. Buyers stay anonymous; their words show in their language with an English line
            underneath.
          </p>
          <div className="mt-8">
            <ReplayBoard compact />
          </div>
          <Link href="/live/demo" className="text-counter-ink mt-6 inline-flex items-center gap-1.5 text-[15px] font-semibold hover:underline">
            Open the full board with the decision tape <ArrowRight size={15} />
          </Link>
        </div>
      </section>

      <section aria-labelledby="how-h" className="mx-auto grid max-w-6xl gap-12 px-5 py-20 lg:grid-cols-2 lg:px-8">
        <div>
          <h2 id="how-h" className="text-[clamp(1.75rem,3vw,2.4rem)] leading-tight font-bold tracking-tight">
            How a market runs
          </h2>
          <ol className="mt-6 flex flex-col">
            {[
              ["Speak", "Send a voice note: what you're selling, how much, where, and the lowest price you'll take. Ọjà reads it back to you before it starts."],
              ["Wait", "Ọjà invites buyers who trade that crop in your state, most reliable first, and bargains with each one in their own language."],
              ["Say yes", "When time is up, Ọjà brings you the best offer. You say yes or no. Phone numbers are swapped only after both of you confirm."],
            ].map(([h, body], i) => (
              <li key={h} className="border-counter-line grid grid-cols-[2.5rem_1fr] gap-x-3 border-t py-5">
                <span className="print text-counter-mute text-[14px]">0{i + 1}</span>
                <div>
                  <h3 className="text-[19px] font-bold">{h}</h3>
                  <p className="text-counter-mute mt-1 text-[15.5px] leading-relaxed">{body}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
        <div>
          <h2 className="text-[clamp(1.75rem,3vw,2.4rem)] leading-tight font-bold tracking-tight">Rules Ọjà can&rsquo;t break</h2>
          <p className="text-counter-mute mt-3 text-[15.5px]">
            These are checked in code before any message goes out, not left to the language model. And Ọjà never touches
            money: the buyer pays the farmer directly.
          </p>
          <ul className="mt-6 flex flex-col">
            {[
              "Never agrees below your floor price, and never tells a buyer what your floor is.",
              "Never invents an offer. If it mentions a rival bid, that bid is real and the amount is exact.",
              "Every price in a message must match the decision behind it, or the message is not sent.",
              "Tells every buyer it is an AI, and stops messaging anyone who says stop.",
              "Logs every decision, and a person can pause any conversation.",
            ].map((r) => (
              <li key={r} className="border-counter-line border-t py-3.5 text-[16px]">
                {r}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <footer className="border-counter-line border-t">
        <div className="text-counter-mute mx-auto flex max-w-6xl flex-wrap justify-between gap-4 px-5 py-8 text-[13px] lg:px-8">
          <span>
            Speaks {Object.values(LANG_NAME).join(", ")}.
          </span>
          <span>Built for Zura Hack 2026.</span>
        </div>
      </footer>
    </main>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-ink-mute">{k}</dt>
      <dd className="font-bold">{v}</dd>
    </div>
  );
}

import { readFile } from "node:fs/promises";
import path from "node:path";
import Image from "next/image";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, Send, Sprout } from "lucide-react";
import { Chip, Wordmark } from "@/components/site/Brand";
import { HowTabs } from "@/components/site/HowTabs";
import { Rules } from "@/components/site/Rules";
import type { ReplayFrame } from "@/lib/useBoard";
import { LANG_NAME } from "@/lib/format";
import hero from "@/public/img/hero-farmer.webp";
import leaves from "@/public/img/maize-kaduna.webp";

const BOT = process.env.NEXT_PUBLIC_TELEGRAM_BOT;

async function lastFrame() {
  const raw = await readFile(path.join(process.cwd(), "public/demo/replay.json"), "utf8");
  const frames = (JSON.parse(raw) as { frames: ReplayFrame[] }).frames;
  return { board: frames[frames.length - 1].board };
}

const NAV = [
  { href: "/", label: "Home", current: true },
  { href: "#how", label: "How it works" },
  { href: "#rules", label: "Rules" },
  { href: "/live/demo", label: "Live board" },
];

export default async function Home() {
  const { board: b } = await lastFrame();

  return (
    <main>
      {/* ---- hero: the farmer in his field ---- */}
      <section className="relative isolate flex h-svh min-h-[36rem] flex-col overflow-hidden">
        <Image
          src={hero}
          alt="A smiling farmer in a straw hat holding fresh tomatoes in his field"
          fill
          priority
          placeholder="blur"
          sizes="100vw"
          className="-z-10 object-cover object-[52%_30%]"
        />
        {/* keeps white type legible without hiding the photo */}
        <div
          aria-hidden
          className="absolute inset-0 -z-10 bg-[linear-gradient(180deg,rgba(12,40,66,0.4)_0%,rgba(12,40,66,0)_24%),linear-gradient(90deg,rgba(6,24,14,0.84)_0%,rgba(6,24,14,0.74)_34%,rgba(6,24,14,0.45)_52%,rgba(6,24,14,0)_70%)] max-md:bg-[linear-gradient(180deg,rgba(6,24,14,0.4)_0%,rgba(6,24,14,0)_16%,rgba(6,24,14,0.05)_30%,rgba(6,24,14,0.78)_50%,rgba(6,24,14,0.9)_100%)]"
        />

        <header className="flex w-full items-center justify-between gap-4 px-5 pt-5 sm:px-8 lg:px-[5vw]">
          <Link href="/" aria-label="Ọjà home">
            <Wordmark tone="white" />
          </Link>
          <nav aria-label="Main" className="glass hidden items-center gap-1 rounded-full p-1 md:flex">
            {NAV.map((n) =>
              n.current ? (
                <span key={n.href} aria-current="page" className="text-ink flex items-center gap-1.5 rounded-full bg-white px-3.5 py-1.5 text-[14px] font-medium">
                  <Sprout size={15} className="text-leaf" strokeWidth={2} /> {n.label}
                </span>
              ) : (
                <Link key={n.href} href={n.href} className="rounded-full px-3.5 py-1.5 text-[14px] text-white/90 transition-colors hover:bg-white/15 hover:text-white">
                  {n.label}
                </Link>
              ),
            )}
          </nav>
          <div className="flex items-center gap-2">
            <Link href="/me" className="hidden rounded-full px-3 py-2.5 text-[14px] font-medium text-white/90 hover:text-white sm:block">
              Sign in
            </Link>
            <Link
              href="/join"
              className="text-ink rounded-full bg-white px-4 py-2.5 text-[14px] font-semibold shadow-[var(--shadow-card)] transition-transform hover:-translate-y-px sm:px-5"
            >
              Sign up
            </Link>
          </div>
        </header>

        <div className="flex w-full flex-1 flex-col justify-end px-5 pb-10 sm:px-8 md:pb-[11vh] lg:px-[5vw]">
          <div>
            <h1 className="text-[clamp(2.4rem,3.3vw,3.4rem)] leading-[1.08] font-semibold tracking-[-0.035em] text-white">
              <span className="block md:whitespace-nowrap">Send one voice note.</span>
              <span className="block md:whitespace-nowrap">
                Ọjà haggles with every <span className="accent text-[1.06em]">buyer</span>.
              </span>
            </h1>
            <p className="mt-5 max-w-[26rem] text-[15.5px] leading-relaxed text-white/90">
              Yorùbá, Hausa, Igbo, Pidgin or English. Ọjà bargains with every matching buyer at once, each in their own language, and brings
              you the best deal for a yes or no.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link
                id="watch"
                href="/live/demo"
                className="bg-lime text-lime-ink hover:bg-lime-2 inline-flex items-center gap-2 rounded-full px-5 py-3 text-[15px] font-semibold transition-colors"
              >
                Watch a recorded market <ArrowUpRight size={17} />
              </Link>
              {BOT ? (
                <a
                  href={`https://t.me/${BOT}?start=farmer`}
                  className="inline-flex items-center gap-2 rounded-full border border-white/70 px-5 py-3 text-[15px] font-medium text-white transition-colors hover:bg-white/10"
                >
                  <Send size={16} /> Open the bot
                </a>
              ) : (
                <Link
                  href="#how"
                  className="inline-flex items-center rounded-full border border-white/70 px-5 py-3 text-[15px] font-medium text-white transition-colors hover:bg-white/10"
                >
                  How it works
                </Link>
              )}
            </div>
          </div>
        </div>

      </section>

      {/* ---- the languages, then what Ọjà is for ---- */}
      <section aria-label="Languages Ọjà speaks" className="border-line border-b">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-5 py-9 md:flex-row md:items-center md:justify-between lg:px-8">
          <p className="text-ink-mute shrink-0 text-[14px] leading-snug">
            <span className="text-ink font-semibold">Speaks</span> the
            <br className="hidden md:block" /> languages farmers sell in
          </p>
          <ul className="flex flex-wrap items-baseline gap-x-10 gap-y-3">
            {[
              ["yo", "Yorùbá"],
              ["ha", "Hausa"],
              ["ig", "Igbo"],
              ["pcm", "Pidgin"],
              ["en", "English"],
            ].map(([l, name]) => (
              <li key={l} lang={l === "pcm" ? "pcm" : l} className="text-ink/70 text-[clamp(1.35rem,2.2vw,1.85rem)] font-semibold tracking-[-0.02em]">
                {name}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section aria-labelledby="why-h" className="mx-auto max-w-6xl px-5 pt-20 lg:px-8">
        <Chip>Why Ọjà</Chip>
        <h2 id="why-h" className="mt-5 text-[clamp(1.75rem,3.6vw,3rem)] leading-[1.18] font-medium tracking-[-0.025em]">
          Ọjà is built for farmers who sell what they grow and can&rsquo;t sit on the phone all day,{" "}
          <span className="text-ink-faint">
            doing the bargaining for them
            <Image
              src={leaves}
              alt=""
              width={132}
              height={52}
              className="mx-2 inline-block h-[0.95em] w-[2.4em] rounded-full object-cover align-[-0.1em]"
            />
            with every buyer, in each buyer&rsquo;s language, and never below their price.
          </span>
        </h2>
      </section>

      {/* ---- how a market runs ---- */}
      <section id="how" aria-labelledby="how-h" className="mx-auto max-w-6xl scroll-mt-6 px-5 pt-28 pb-20 lg:px-8">
        <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
          <h2 id="how-h" className="text-[clamp(2rem,4vw,3.1rem)] leading-[1.05] font-semibold tracking-[-0.03em]">
            One voice note in.
            <span className="accent block">The best deal out.</span>
          </h2>
          <p className="text-ink-mute max-w-sm text-[15px] leading-relaxed lg:pb-1.5">
            Ọjà invites buyers who trade the crop in the farmer&rsquo;s state, bargains with each one in their own language, and keeps
            every price above the farmer&rsquo;s floor.
          </p>
        </div>
        <div className="mt-10">
          <HowTabs board={b} />
        </div>
        <Link href="/live/demo" className="text-ink mt-5 inline-flex items-center gap-1.5 text-[15px] font-semibold hover:underline">
          Open the full board with every decision <ArrowRight size={15} />
        </Link>
      </section>

      {/* ---- rules ---- */}
      <section id="rules" aria-labelledby="rules-h" className="mx-auto grid max-w-6xl scroll-mt-6 gap-10 px-5 pb-24 lg:grid-cols-[minmax(0,1fr)_minmax(0,0.9fr)] lg:px-8">
        <div>
          <h2 id="rules-h" className="text-[clamp(2rem,4vw,3.1rem)] leading-[1.05] font-semibold tracking-[-0.03em]">
            Rules Ọjà
            <span className="accent block">can&rsquo;t break.</span>
          </h2>
          <p className="text-ink-mute mt-4 max-w-md text-[15px] leading-relaxed">
            Checked in code before any message goes out, not left to the language model. Each one has tests.
          </p>
          <div className="mt-8">
            <Rules />
          </div>
        </div>
        <figure className="relative isolate min-h-[26rem] overflow-hidden rounded-[28px] lg:mt-2">
          <Image
            src={leaves}
            alt="Maize plants in a field in Kaduna"
            fill
            placeholder="blur"
            sizes="(min-width: 1024px) 34rem, 100vw"
            className="-z-10 object-cover"
          />
          <figcaption className="card absolute inset-x-4 bottom-4 p-5 sm:inset-x-5 sm:bottom-5">
            <p className="text-[17px] leading-snug font-semibold">Ọjà never touches the money.</p>
            <p className="text-ink-mute mt-1.5 text-[14px] leading-relaxed">
              The buyer pays the farmer directly at pickup. Ọjà never stores bank details.
            </p>
          </figcaption>
        </figure>
      </section>

      <footer className="border-line border-t">
        <div className="text-ink-mute mx-auto flex max-w-6xl flex-col gap-5 px-5 py-10 text-[13px] lg:flex-row lg:items-start lg:justify-between lg:px-8">
          <div className="flex flex-col gap-3">
            <Wordmark size={28} />
            <span>Speaks {Object.values(LANG_NAME).join(", ")}. Built for Zura Hack 2026.</span>
          </div>
          <p className="max-w-md leading-relaxed lg:text-right">
            Rules photo: maize in Kaduna by{" "}
            <a className="underline" href="https://commons.wikimedia.org/wiki/File:Maize_cultivation,_Kaduna_city,_Nigeria_05.jpg">
              Onisp
            </a>
            , <a className="underline" href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>, resized.
          </p>
        </div>
      </footer>
    </main>
  );
}

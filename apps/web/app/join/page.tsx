import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, Send, ShoppingBag, Store, Truck, Wheat } from "lucide-react";
import { Chip } from "@/components/site/Brand";
import { SiteHeader } from "@/components/site/SiteHeader";
import { Cmd } from "@/components/account/SignIn";

export const metadata: Metadata = {
  title: "Sign up · Ọjà",
  description: "Sign up for Ọjà on Telegram as a farmer, a buyer or an online vendor, in Yorùbá, Hausa, Igbo, Pidgin or English.",
};

const BOT = process.env.NEXT_PUBLIC_TELEGRAM_BOT;

const ROLES = [
  {
    start: "farmer",
    icon: Wheat,
    title: "I sell farm produce",
    who: "Farmers",
    body: "Send one voice note saying what you have and your lowest price. Ọjà bargains with every matching buyer and brings you the best offer.",
    asks: ["Your language", "Your town or LGA (or share your location)", "Your name, if you want to give it", "Your yes to the privacy notice"],
  },
  {
    start: "buyer",
    icon: Truck,
    title: "I buy farm produce",
    who: "Aggregators, processors, restaurants, traders",
    body: "Ọjà messages you in your language when a farmer near you has what you buy. Reply with your price in text or a voice note.",
    asks: ["Your language", "What kind of buyer you are", "The crops you buy", "The states you buy in", "How much you buy at once", "Whether you can collect from the farm"],
  },
  {
    start: "vendor",
    icon: Store,
    title: "I sell online",
    who: "Instagram and WhatsApp vendors",
    body: "Shoppers tell Ọjà what they want. Ọjà asks matching vendors for their best price and shows the shopper any scam warning signs.",
    asks: ["Your language", "What you sell", "Your town", "The name on your bank account (never the number)", "Your Instagram or WhatsApp handle", "How long you've been selling"],
  },
] as const;

export default function JoinPage() {
  return (
    <main className="min-h-svh pb-24">
      <SiteHeader current="/join" />

      <div className="mx-auto max-w-6xl px-5 pt-14 lg:px-8">
        <div className="grid gap-6 md:grid-cols-[minmax(0,1fr)_minmax(0,26rem)] md:items-end">
          <h1 className="text-ink text-[clamp(2.3rem,4.4vw,3.6rem)] leading-[1.04] font-semibold tracking-[-0.035em]">
            Sign up in Telegram.
            <span className="accent block font-normal">About a minute.</span>
          </h1>
          <p className="text-ink-mute text-[16px] leading-relaxed">
            Ọjà lives in a Telegram chat, so there&apos;s no app to install and no password. Pick what you do below, press start, and answer a
            few questions in your own language.
          </p>
        </div>

        <ul className="mt-12 grid gap-5 lg:grid-cols-3">
          {ROLES.map((r) => (
            <li key={r.start} className="card flex flex-col p-6 sm:p-7">
              <div className="flex items-center gap-3">
                <span className="bg-lime text-leaf grid size-11 place-items-center rounded-2xl">
                  <r.icon size={21} strokeWidth={2} />
                </span>
                <p className="text-ink-faint text-[13px] leading-tight">{r.who}</p>
              </div>
              <h2 className="text-ink mt-5 text-[22px] font-semibold tracking-[-0.015em]">{r.title}</h2>
              <p className="text-ink-mute mt-2 text-[15px] leading-relaxed">{r.body}</p>
              <p className="text-ink mt-5 text-[13.5px] font-medium">Ọjà will ask for</p>
              <ol className="text-ink-mute mt-2 grid gap-1.5 text-[14px]">
                {r.asks.map((a, i) => (
                  <li key={a} className="flex gap-2.5">
                    <span className="num text-ink-faint w-4 shrink-0 text-right">{i + 1}</span>
                    {a}
                  </li>
                ))}
              </ol>
              <div className="mt-auto pt-7">
                {BOT ? (
                  <a
                    href={`https://t.me/${BOT}?start=${r.start}`}
                    className="bg-ink inline-flex w-full items-center justify-center gap-2 rounded-full px-5 py-3 text-[15px] font-semibold text-white transition-opacity hover:opacity-90"
                  >
                    <Send size={16} /> Start in Telegram
                  </a>
                ) : (
                  <p className="bg-surface-2 text-ink-mute rounded-2xl px-4 py-3 text-[14px] leading-snug">
                    In the Ọjà bot, send <Cmd>/start {r.start}</Cmd>
                  </p>
                )}
              </div>
            </li>
          ))}
        </ul>

        <p className="text-ink-mute mt-6 flex items-center gap-2 text-[14.5px]">
          <ShoppingBag size={16} className="text-leaf shrink-0" />
          Just want to buy something from online vendors?{" "}
          {BOT ? (
            <a href={`https://t.me/${BOT}?start=shop`} className="text-ink font-semibold underline underline-offset-2">
              Start as a shopper
            </a>
          ) : (
            <span>
              Send <Cmd>/shop</Cmd> to the bot.
            </span>
          )}
        </p>

        <div className="mt-16 grid gap-5 md:grid-cols-2">
          <section aria-labelledby="after" className="card p-6 sm:p-8">
            <Chip>After you sign up</Chip>
            <h2 id="after" className="text-ink mt-4 text-[22px] font-semibold tracking-[-0.015em]">
              Your profile, in the chat or on the web
            </h2>
            <ul className="text-ink-mute mt-4 grid gap-3 text-[15px] leading-snug">
              <li>
                <Cmd>/profile</Cmd> shows what Ọjà knows about you. <Cmd>/language</Cmd> changes the language.
              </li>
              <li>
                <Cmd>/web</Cmd> sends you a one-time link to edit your profile here, see your markets and sign out.
              </li>
              <li>
                <Cmd>/delete</Cmd> removes everything Ọjà holds about you, at any time.
              </li>
            </ul>
            <Link href="/me" className="text-ink mt-6 inline-flex items-center gap-1.5 text-[15px] font-semibold hover:underline">
              Already signed up? Open your profile <ArrowRight size={16} />
            </Link>
          </section>

          <section aria-labelledby="kept" className="card p-6 sm:p-8">
            <Chip>Privacy</Chip>
            <h2 id="kept" className="text-ink mt-4 text-[22px] font-semibold tracking-[-0.015em]">
              What Ọjà keeps, and why
            </h2>
            <ul className="text-ink-mute mt-4 grid gap-3 text-[15px] leading-snug">
              <li>Your messages, voice notes, location and offers, so it can bargain for you.</li>
              <li>Voice notes for 90 days; messages and deals for 2 years.</li>
              <li>Your phone number goes only to the other side of a deal you have both confirmed, never to the public board.</li>
              <li>Ọjà never touches money and never asks for a bank account number.</li>
            </ul>
          </section>
        </div>
      </div>
    </main>
  );
}

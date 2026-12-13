import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight, Phone, Send, ShieldCheck } from "lucide-react";
import { Chip } from "@/components/site/Brand";
import { SiteHeader } from "@/components/site/SiteHeader";
import { ProfileForm } from "@/components/account/ProfileForm";
import { DeleteAccount, SignOutButton } from "@/components/account/AccountActions";
import { Cmd } from "@/components/account/SignIn";
import type { ActivityItem, Profile, ProfileOptions } from "@/lib/account";
import { ROLE_LABEL } from "@/lib/account";
import { LANG_NAME, naira } from "@/lib/format";
import { ApiDown, SERVER_API, memberFetch, sessionToken } from "@/lib/session";

export const metadata: Metadata = { title: "Your profile · Ọjà", robots: { index: false } };
export const dynamic = "force-dynamic";

const BOT = process.env.NEXT_PUBLIC_TELEGRAM_BOT;

type Loaded =
  | { kind: "signed_out" }
  | { kind: "down" }
  | { kind: "ok"; profile: Profile; activity: ActivityItem[]; options: ProfileOptions };

async function load(): Promise<Loaded> {
  if (!(await sessionToken())) return { kind: "signed_out" };
  try {
    const [p, a, o] = await Promise.all([
      memberFetch("/api/me"),
      memberFetch("/api/me/activity"),
      fetch(`${SERVER_API}/api/profile-options`, { next: { revalidate: 3600 } }),
    ]);
    if (p.status === 401) return { kind: "signed_out" };
    if (!p.ok || !a.ok || !o.ok) return { kind: "down" };
    return { kind: "ok", profile: await p.json(), activity: await a.json(), options: await o.json() };
  } catch (e) {
    if (e instanceof ApiDown || e instanceof TypeError) return { kind: "down" };
    throw e;
  }
}

export default async function MePage({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const sp = await searchParams;
  const data = await load();

  return (
    <main className="min-h-svh pb-24">
      <SiteHeader current="/me" />
      {data.kind === "ok" ? (
        <SignedIn {...data} />
      ) : (
        <div className="mx-auto max-w-md px-5 pt-16">
          {sp.deleted ? (
            <Notice title="Your data has been deleted">
              Your profile, messages, voice notes and markets are gone, and every browser has been signed out. You can sign up again any time
              with <Cmd>/start</Cmd>.
            </Notice>
          ) : data.kind === "down" ? (
            <Notice title="We can't load your profile right now">
              Ọjà&apos;s server isn&apos;t answering. Your details are safe. Please try again in a minute.
            </Notice>
          ) : (
            <Notice title={sp.signed_out ? "You're signed out" : "Sign in to see your profile"}>
              Ọjà has no passwords: your Telegram account is your sign-in. Send <Cmd>/web</Cmd> to the bot and tap the link it sends you. New
              here?{" "}
              <Link href="/join" className="text-ink font-semibold underline underline-offset-2">
                Sign up first
              </Link>
              .
              {BOT && (
                <a
                  href={`https://t.me/${BOT}`}
                  className="bg-ink mt-6 flex w-fit items-center gap-2 rounded-full px-5 py-3 text-[15px] font-semibold text-white hover:opacity-90"
                >
                  <Send size={16} /> Open the bot
                </a>
              )}
            </Notice>
          )}
        </div>
      )}
    </main>
  );
}

function Notice({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="card p-7">
      <h1 className="text-ink text-[26px] leading-tight font-semibold tracking-[-0.02em]">{title}</h1>
      <div className="text-ink-mute mt-3 text-[15px] leading-relaxed">{children}</div>
    </div>
  );
}

const date = (iso: string) => new Date(iso).toLocaleDateString("en-NG", { day: "numeric", month: "long", year: "numeric" });

function SignedIn({ profile: p, activity, options }: { profile: Profile; activity: ActivityItem[]; options: ProfileOptions }) {
  const name = p.display_name || "there";
  return (
    <div className="mx-auto max-w-6xl px-5 pt-12 lg:px-8">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <Chip tone="lime">{ROLE_LABEL[p.role]}</Chip>
          <h1 className="text-ink mt-4 text-[clamp(2rem,3.4vw,2.9rem)] leading-[1.05] font-semibold tracking-[-0.03em]">
            Hello, <span className="accent">{name}</span>
          </h1>
          <p className="text-ink-mute mt-2 text-[15px]">
            Signed up through Telegram on {date(p.member_since)} · Ọjà speaks {LANG_NAME[p.preferred_language]} with you
          </p>
        </div>
        <SignOutButton />
      </div>

      <div className="mt-10 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="grid gap-6">
          <section aria-labelledby="details" className="card p-6 sm:p-8">
            <h2 id="details" className="text-ink text-[20px] font-semibold tracking-[-0.01em]">
              Your details
            </h2>
            <p className="text-ink-mute mt-1 text-[14px]">
              These decide who Ọjà talks to for you and how. To change your role, send <Cmd>/start</Cmd> to the bot.
            </p>
            <ProfileForm profile={p} options={options} />
          </section>
          <Activity items={activity} role={p.role} />
        </div>

        <aside className="flex flex-col gap-6">
          <section aria-labelledby="privacy" className="card p-6">
            <h2 id="privacy" className="text-ink flex items-center gap-2 text-[17px] font-semibold">
              <ShieldCheck size={18} className="text-leaf" /> Privacy
            </h2>
            <ul className="text-ink-mute mt-3 space-y-2.5 text-[14px] leading-snug">
              <li className="flex gap-2">
                <Phone size={15} className="text-ink-faint mt-0.5 shrink-0" />
                {p.has_phone
                  ? "Your phone number is on file. Ọjà shares it only with the other side of a deal you've both confirmed."
                  : "No phone number on file. Ọjà asks for it only after you confirm a deal."}
              </li>
              <li>Ọjà never takes or holds money, and stores no bank account numbers.</li>
              <li>Voice notes are kept for 90 days; messages and deals for 2 years.</li>
              {p.consent_at && <li>You agreed to the privacy notice on {date(p.consent_at)}.</li>}
            </ul>
          </section>
          <DeleteAccount />
        </aside>
      </div>
    </div>
  );
}

const STATUS: Record<string, string> = {
  draft: "Draft",
  awaiting_readback: "Waiting for your yes",
  active: "Bargaining now",
  closing: "Closing",
  closed_won: "Sold",
  closed_no_deal: "No deal",
  cancelled: "Cancelled",
  invited: "Invited",
  engaged: "Talking",
  offer_made: "Offer made",
  countered: "Countered",
  accepted: "Accepted",
  released: "Released",
  declined: "Declined",
  timeout: "Timed out",
  paused: "Paused",
};

function Activity({ items, role }: { items: ActivityItem[]; role: Profile["role"] }) {
  const own = role === "farmer" || role === "shopper";
  return (
    <section aria-labelledby="activity">
      <div className="card p-6 sm:p-8">
        <h2 id="activity" className="text-ink text-[20px] font-semibold tracking-[-0.01em]">
          {own ? "Your markets" : "Markets you were invited to"}
        </h2>
        {items.length === 0 ? (
          <p className="text-ink-mute mt-2 text-[15px]">
            {role === "farmer"
              ? "Nothing yet. Send the bot a voice note saying what you're selling, how much, and your lowest price."
              : role === "shopper"
                ? "Nothing yet. Tell the bot what you want to buy and your maximum price."
                : "Nothing yet. Ọjà will message you on Telegram when something matches what you buy or sell."}
          </p>
        ) : (
          <ul className="divide-line mt-4 divide-y">
            {items.map((it) => (
              <li key={it.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-4">
                <div className="min-w-0">
                  <p className="text-ink text-[15.5px] font-semibold capitalize">
                    {[it.quantity != null ? it.quantity.toLocaleString("en-NG") : null, it.title].filter(Boolean).join(" ")}
                    {it.location && <span className="text-ink-mute font-normal normal-case"> · {it.location}</span>}
                  </p>
                  <p className="text-ink-faint mt-0.5 text-[13px]">{date(it.created_at)}</p>
                </div>
                <div className="flex items-center gap-4">
                  {it.kind === "own" && it.deal_price_ngn != null && (
                    <span className="num text-ink text-[15px] font-semibold">{naira(it.deal_price_ngn)}</span>
                  )}
                  {it.kind === "invited" && it.your_best_offer_ngn != null && (
                    <span className="text-ink-mute text-[14px]">
                      Your offer <span className="num text-ink font-semibold">{naira(it.your_best_offer_ngn)}</span>
                    </span>
                  )}
                  <Chip tone={it.status === "closed_won" || it.won ? "lime" : "plain"}>{it.won ? "You won" : (STATUS[it.status] ?? it.status)}</Chip>
                  {it.board_path && (
                    <Link href={it.board_path} className="text-ink inline-flex items-center gap-1 text-[14px] font-semibold hover:underline">
                      Board <ArrowUpRight size={15} />
                    </Link>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}

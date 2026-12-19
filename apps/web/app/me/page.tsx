import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight, Phone, Send, ShieldCheck } from "lucide-react";
import { SignInPanel } from "@/components/account/SignInPanel";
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
      ) : sp.deleted || data.kind === "down" ? (
        <div className="mx-auto max-w-md px-5 pt-16">
          {sp.deleted ? (
            <Notice title="Your data has been deleted">
              Your profile, messages, voice notes and markets are gone, and every browser has been signed out. You can sign up again any time
              with <Cmd>/start</Cmd>.
            </Notice>
          ) : (
            <Notice title="We can't load your profile right now">
              Ọjà&apos;s server isn&apos;t answering. Your details are safe. Please try again in a minute.
            </Notice>
          )}
        </div>
      ) : (
        <SignInPanel
          title={sp.signed_out ? "You're signed out." : "Sign in to see your profile."}
          bot={BOT}
          intro={<>Your markets, offers and details live here. Your Telegram account is your sign-in: ask the bot for a link.</>}
        />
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
  const first = (p.display_name || "").split(" ")[0] || "there";
  const own = p.role === "farmer" || p.role === "shopper";
  return (
    <div className="mx-auto max-w-6xl px-5 pt-10 lg:px-8">
      <div className="flex flex-col gap-5 md:flex-row md:items-end md:justify-between">
        <div className="min-w-0">
          <Chip tone="lime">{ROLE_LABEL[p.role]}</Chip>
          <h1 className="text-ink mt-4 text-[clamp(2rem,3.4vw,2.9rem)] leading-[1.05] font-semibold tracking-[-0.03em]">
            Hello, {first}.
            <span className="accent text-ink-mute block">{own ? "Here are your markets." : "Here is what Ọjà sent you."}</span>
          </h1>
          <p className="text-ink-mute mt-3 text-[15px]">
            Member since {date(p.member_since)} · Ọjà speaks {LANG_NAME[p.preferred_language]} with you
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2.5">
          {BOT && (
            <a
              href={`https://t.me/${BOT}`}
              className="bg-ink inline-flex items-center gap-2 rounded-full px-4 py-2.5 text-[14px] font-semibold text-white transition-opacity hover:opacity-90"
            >
              <Send size={15} /> Open the bot
            </a>
          )}
          <SignOutButton />
        </div>
      </div>

      <Summary items={activity} own={own} />

      <div className="mt-6 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="grid min-w-0 gap-6">
          <Activity items={activity} role={p.role} />
          <section aria-labelledby="details" className="card p-6 sm:p-8">
            <h2 id="details" className="text-ink text-[20px] font-semibold tracking-[-0.01em]">
              Your details
            </h2>
            <p className="text-ink-mute mt-1 text-[14px]">
              These decide who Ọjà talks to for you and how. To change your role, send <Cmd>/start</Cmd> to the bot.
            </p>
            <ProfileForm profile={p} options={options} />
          </section>
        </div>

        <aside className="flex flex-col gap-6 lg:sticky lg:top-6">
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

const LIVE = new Set(["draft", "awaiting_readback", "active", "closing", "invited", "engaged", "offer_made", "countered"]);

/** Four facts, read before anything else: what happened to the member's markets. */
function Summary({ items, own }: { items: ActivityItem[]; own: boolean }) {
  const sold = items.filter((i) => (own ? i.status === "closed_won" : i.won));
  const live = items.filter((i) => LIVE.has(i.status));
  const value = sold.reduce((n, i) => n + (i.deal_price_ngn ?? 0) * (i.quantity ?? 0), 0);
  const stats: [string, string, string?][] = own
    ? [
        ["Markets", String(items.length)],
        ["Bargaining now", String(live.length)],
        ["Sold", String(sold.length)],
        ["Sold for", value ? naira(value) : "—", value ? "in total" : undefined],
      ]
    : [
        ["Invitations", String(items.length)],
        ["Still open", String(live.length)],
        ["Offers you made", String(items.filter((i) => i.your_best_offer_ngn != null).length)],
        ["Won", String(sold.length)],
      ];
  return (
    <dl className="card bg-line mt-8 grid grid-cols-2 gap-px overflow-hidden sm:grid-cols-4">
      {stats.map(([k, v, note]) => (
        <div key={k} className="bg-surface px-5 py-4 sm:px-6 sm:py-5">
          <dt className="text-ink-mute text-[13px] font-medium">{k}</dt>
          <dd className="num text-ink mt-1.5 text-[1.6rem] leading-none font-semibold tracking-[-0.02em]">
            {v}
            {note && <span className="text-ink-faint mt-1 block text-[12.5px] font-normal tracking-normal">{note}</span>}
          </dd>
        </div>
      ))}
    </dl>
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

function lot(it: ActivityItem) {
  const qty = it.quantity != null ? it.quantity.toLocaleString("en-NG") : null;
  const what = it.title_en || it.title || "Market";
  return [qty, it.unit_label, it.unit_label ? `of ${what}` : what].filter(Boolean).join(" ");
}

function Activity({ items, role }: { items: ActivityItem[]; role: Profile["role"] }) {
  const own = role === "farmer" || role === "shopper";
  return (
    <section aria-labelledby="activity" className="card p-6 sm:p-8">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="activity" className="text-ink text-[20px] font-semibold tracking-[-0.01em]">
          {own ? "Your markets" : "Markets you were invited to"}
        </h2>
        {items.length > 0 && <span className="num text-ink-faint text-[13px]">{items.length} in all</span>}
      </div>
      {items.length === 0 ? (
        <div className="bg-surface-2 mt-5 rounded-2xl px-5 py-8 text-center">
          <p className="text-ink text-[15.5px] font-semibold">Nothing here yet</p>
          <p className="text-ink-mute mx-auto mt-1.5 max-w-md text-[14.5px] leading-relaxed">
            {role === "farmer"
              ? "Send the bot a voice note saying what you're selling, how much, and your lowest price. Your market shows up here."
              : role === "shopper"
                ? "Tell the bot what you want to buy and your maximum price. Your search shows up here."
                : "Ọjà will message you on Telegram when something matches what you buy or sell."}
          </p>
        </div>
      ) : (
        <ul className="divide-line mt-4 divide-y">
          {items.map((it) => {
            const won = it.status === "closed_won" || it.won;
            const live = LIVE.has(it.status);
            const local =
              it.title && it.title_en && it.title.toLowerCase() !== it.title_en.toLowerCase()
                ? it.title.charAt(0).toUpperCase() + it.title.slice(1)
                : null;
            return (
              <li key={it.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-4">
                <div className="min-w-0">
                  <p className="text-ink text-[15.5px] font-semibold first-letter:uppercase">{lot(it)}</p>
                  <p className="text-ink-faint mt-0.5 text-[13px]">
                    {[local, it.location, date(it.created_at)].filter(Boolean).join(" · ")}
                  </p>
                </div>
                <div className="flex items-center gap-4">
                  {it.kind === "own" && it.deal_price_ngn != null && (
                    <span className="text-right">
                      <span className="num text-ink block text-[15px] font-semibold">{naira(it.deal_price_ngn)}</span>
                      {it.quantity != null && (
                        <span className="num text-ink-faint block text-[12px]">total {naira(it.deal_price_ngn * it.quantity)}</span>
                      )}
                    </span>
                  )}
                  {it.kind === "invited" && it.your_best_offer_ngn != null && (
                    <span className="text-ink-mute text-[14px]">
                      Your offer <span className="num text-ink font-semibold">{naira(it.your_best_offer_ngn)}</span>
                    </span>
                  )}
                  <Chip tone={won ? "lime" : "plain"} dot={won || live}>
                    {it.won ? "You won" : (STATUS[it.status] ?? it.status)}
                  </Chip>
                  {it.board_path && (
                    <Link
                      href={it.board_path}
                      className="border-line text-ink hover:border-line-strong hover:bg-surface-2 inline-flex items-center gap-1 rounded-full border px-3 py-1.5 text-[13.5px] font-semibold transition-colors"
                    >
                      Board <ArrowUpRight size={14} />
                    </Link>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

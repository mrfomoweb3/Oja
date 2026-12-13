import type { BoardThread } from "@/lib/types";
import { LANG_NAME, langCode, naira } from "@/lib/format";

const STATUS_TEXT: Record<string, (t: BoardThread) => string> = {
  invited: () => "asked for their price",
  engaged: () => "talking",
  offer_made: () => "made an offer",
  countered: (t) => `we asked ${naira(t.our_ask_ngn)}`,
  best: () => "leading offer",
  confirming: () => "confirming the deal",
  won: () => "won the lot",
  released: () => "released with thanks",
  declined: () => "said stop · opted out",
  timeout: () => "did not confirm in time",
  paused: () => "paused by an admin",
};

const LEAD = new Set(["best", "confirming", "won"]);
const OUT = new Set(["released", "declined", "timeout"]);

export function Roll({ t, floor, unitOne, ownerLang }: { t: BoardThread; floor: number | null; unitOne: string; ownerLang?: string }) {
  const won = t.status === "won";
  const lead = LEAD.has(t.status);
  const out = OUT.has(t.status);
  const lines = t.messages.slice(-4);
  const trail = t.trail.slice(-3);
  const above = floor != null && t.best_offer_ngn != null ? t.best_offer_ngn >= floor : null;
  const lang = t.lang ? LANG_NAME[t.lang] : "";

  return (
    <article
      aria-label={`${t.alias}, ${lang}${t.best_offer_ngn ? `, best offer ${naira(t.best_offer_ngn)}` : ""}, ${STATUS_TEXT[t.status]?.(t) ?? t.status}`}
      className="flex min-w-0 flex-col"
      data-ownerlang={ownerLang}
    >
      <div className="roller mx-[-5px] h-3 rounded-full" aria-hidden />
      <div
        className={`paper torn-bottom relative flex h-[var(--roll-h)] flex-col px-3.5 pt-3 transition-colors duration-700 ${
          won ? "!bg-lead !text-white" : out ? "!bg-paper-2" : ""
        }`}
      >
        <header className="flex items-baseline justify-between gap-2">
          <h3 className="truncate text-[15px] font-bold tracking-tight">{t.alias}</h3>
          <span
            className={`print shrink-0 rounded-[3px] border px-1.5 py-px text-[11px] font-bold ${
              won ? "border-white/60" : "border-ink/40"
            }`}
            title={lang}
          >
            {langCode(t.lang)}
          </span>
        </header>
        <p className={`print mt-0.5 truncate text-[11px] ${won ? "text-white/80" : "text-ink-mute"}`}>
          {lang}
          {t.state ? ` · ${t.state}` : ""}
          {t.simulated ? " · simulated" : ""}
        </p>
        <div className={`rule-dashed mt-2.5 ${won ? "text-white/50" : "text-ink/35"}`} aria-hidden />

        <ol className="mt-2 flex min-h-0 flex-1 flex-col justify-end gap-2.5 overflow-hidden [mask-image:linear-gradient(to_bottom,transparent,black_2.5rem)]" aria-label="Latest messages">
          {lines.map((m, i) => (
            <li key={`${m.at}-${i}`} className="feed-in min-w-0">
              <p className={`print text-[10px] font-bold uppercase tracking-wide ${won ? "text-white/70" : "text-ink-faint"}`}>
                {m.dir === "out" ? "Ọjà" : t.alias.replace("Buyer ", "Buyer ")}
                {m.voice ? " · voice" : ""}
              </p>
              <p lang={m.lang ?? undefined} className="mt-0.5 text-[13px] leading-snug [overflow-wrap:anywhere]">
                {m.text}
              </p>
              {m.gloss && m.lang !== "en" && (
                <p lang="en" className={`mt-0.5 text-[11.5px] leading-snug italic ${won ? "text-white/75" : "text-ink-mute"}`}>
                  {m.gloss}
                </p>
              )}
            </li>
          ))}
        </ol>

        <div className="mt-3">
          {trail.length > 1 && (
            <p className={`print mb-1.5 truncate text-[11px] ${won ? "text-white/80" : "text-ink-mute"}`} aria-label="Offer trail">
              {trail.map((a) => naira(a)).join("  ›  ")}
            </p>
          )}
          <div className={`flex items-center gap-2 ${won ? "text-white/60" : "text-ink/45"}`} aria-hidden>
            <div className="rule-dashed flex-1" />
            <span className={`print text-[10px] font-bold uppercase tracking-wide ${won ? "text-white/85" : "text-ink-mute"}`}>
              floor {naira(floor)}
            </span>
          </div>
          <p
            key={t.best_offer_ngn ?? "none"}
            className={`print figure-in mt-1.5 text-[clamp(1.6rem,2.3vw,2.25rem)] leading-none font-bold tracking-tight ${
              won ? "text-white" : lead ? "text-lead" : t.best_offer_ngn && above !== false ? "text-ink" : "text-ink-faint"
            }`}
          >
            {t.best_offer_ngn ? naira(t.best_offer_ngn) : "₦ ···"}
          </p>
          <p className={`print mt-1 text-[11px] ${won ? "text-white/85" : "text-ink-mute"}`}>
            {t.best_offer_ngn ? `a ${unitOne}` : "no offer yet"}
            {above === false && !won && <span className="text-ink ml-1.5 rounded-[2px] border border-current px-1 font-bold uppercase">below floor</span>}
          </p>
          <p
            className={`print mt-2 border-t pt-1.5 text-[11px] font-bold uppercase tracking-wide ${
              won ? "border-white/40 text-white" : lead ? "border-ink/20 text-lead" : "border-ink/20 text-ink-mute"
            }`}
          >
            {STATUS_TEXT[t.status]?.(t) ?? t.status}
          </p>
        </div>
      </div>
    </article>
  );
}

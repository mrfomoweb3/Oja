import { BadgeCheck, Bot, Hand, ScrollText, ShieldCheck } from "lucide-react";

const RULES = [
  {
    icon: ShieldCheck,
    title: "Never below the floor, and never tells anyone the floor",
    body: "Every outgoing price is compared with the farmer's lowest price before it is sent. A message that would agree to less, or mention the floor, is blocked.",
  },
  {
    icon: BadgeCheck,
    title: "Never invents an offer",
    body: "If Ọjà tells a buyer someone else bid more, that bid is in the offers ledger and the amount is exact. Market prices are only quoted when they're real.",
  },
  {
    icon: ScrollText,
    title: "Every number matches the decision behind it",
    body: "The language model writes the words; code checks every amount against the decision. If they differ, it rewrites once, then falls back to a hand-written message.",
  },
  {
    icon: Bot,
    title: "Says it's an AI, and stops when told to",
    body: "Every buyer is told up front they're talking to an AI agent. “Stop” in any of the five languages ends the conversation for good.",
  },
  {
    icon: Hand,
    title: "A person can pause any conversation",
    body: "Every decision is logged with its reason. An admin can read any transcript, pause a thread, block a buyer or cancel a listing.",
  },
];

/** The guards as accordion rows: closed they read as a list, open they explain. No script needed. */
export function Rules() {
  return (
    <ul className="flex flex-col gap-2.5">
      {RULES.map(({ icon: Icon, title, body }, i) => (
        <li key={title}>
          <details className="group bg-surface rounded-2xl shadow-[var(--shadow-card)]" open={i === 0}>
            <summary className="flex cursor-pointer list-none items-center gap-3 px-3.5 py-3 [&::-webkit-details-marker]:hidden">
              <span className="bg-surface-2 text-ink grid size-9 shrink-0 place-items-center rounded-xl">
                <Icon size={17} strokeWidth={1.8} />
              </span>
              <span className="flex-1 text-[15px] font-medium">{title}</span>
              <span aria-hidden className="text-ink-mute relative mr-1 size-3.5">
                <span className="absolute top-1/2 left-0 h-px w-full -translate-y-1/2 bg-current" />
                <span className="absolute top-0 left-1/2 h-full w-px -translate-x-1/2 bg-current transition-transform duration-300 group-open:rotate-90" />
              </span>
            </summary>
            <p className="text-ink-mute px-3.5 pb-4 pl-[3.875rem] text-[14.5px] leading-relaxed">{body}</p>
          </details>
        </li>
      ))}
    </ul>
  );
}

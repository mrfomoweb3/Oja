import Link from "next/link";
import { ArrowRight, Send } from "lucide-react";
import { LogoMark } from "@/components/site/Brand";

/**
 * Sign-in instructions for a signed-out visitor: three steps on the left, and on the right the
 * exchange they will see in Telegram (the bot's real English wording for /web).
 */
export function SignInPanel({
  title,
  intro,
  bot,
  children,
}: {
  title: string;
  intro: React.ReactNode;
  bot?: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="mx-auto grid max-w-6xl items-center gap-8 px-5 pt-10 pb-24 sm:pt-16 lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)] lg:gap-14 lg:px-8">
      <div>
        <h1 className="text-ink text-[clamp(2rem,3.6vw,3rem)] leading-[1.04] font-semibold tracking-[-0.03em] text-balance">
          {title}
          <span className="accent text-ink-mute block">No password needed.</span>
        </h1>
        <div className="text-ink-mute mt-4 max-w-[34rem] text-[16px] leading-relaxed">{intro}</div>

        <ol className="mt-8 grid max-w-[34rem] gap-3">
          <Step n={1} title={bot ? `Open @${bot} in Telegram` : "Open the Ọjà bot in Telegram"}>
            The same chat you signed up in.
          </Step>
          <Step n={2} title={<>Send <Cmd>/web</Cmd></>}>The bot replies with a one-time link.</Step>
          <Step n={3} title="Tap the link, then Continue">
            The link works once, for 15 minutes. This browser then stays signed in for 30 days.
          </Step>
        </ol>

        <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-3">
          {bot && (
            <a
              href={`https://t.me/${bot}`}
              className="bg-ink inline-flex items-center gap-2 rounded-full px-5 py-3 text-[15px] font-semibold text-white transition-opacity hover:opacity-90"
            >
              <Send size={16} /> Open the bot
            </a>
          )}
          <Link href="/join" className="text-ink inline-flex items-center gap-1.5 text-[15px] font-semibold hover:underline">
            New to Ọjà? Sign up <ArrowRight size={16} />
          </Link>
        </div>
        {children}
      </div>

      <ChatPreview bot={bot} />
    </div>
  );
}

function Step({ n, title, children }: { n: number; title: React.ReactNode; children: React.ReactNode }) {
  return (
    <li className="bg-surface flex gap-4 rounded-2xl p-4 shadow-[var(--shadow-card)]">
      <span className="num bg-surface-2 text-ink grid size-8 shrink-0 place-items-center rounded-full text-[14px] font-semibold">{n}</span>
      <div className="min-w-0 pt-0.5">
        <p className="text-ink text-[15.5px] font-semibold">{title}</p>
        <p className="text-ink-mute mt-0.5 text-[14px] leading-snug">{children}</p>
      </div>
    </li>
  );
}

/** What the visitor will see in Telegram. Illustration only: hidden from screen readers (the steps say it). */
function ChatPreview({ bot }: { bot?: string }) {
  return (
    <figure aria-hidden className="card mx-auto w-full max-w-[26rem] overflow-hidden">
      <div className="border-line flex items-center gap-3 border-b px-5 py-4">
        <LogoMark size={36} />
        <div className="min-w-0">
          <p className="text-ink text-[15px] font-semibold">Ọjà</p>
          <p className="text-ink-faint truncate text-[12.5px]">{bot ? `@${bot}` : "bot"}</p>
        </div>
      </div>
      <div className="bg-surface-2 flex flex-col gap-3 px-4 py-6">
        <p className="bg-leaf ml-auto rounded-2xl rounded-br-md px-3.5 py-2 font-mono text-[14px] text-white">/web</p>
        <div className="bg-surface border-line max-w-[85%] rounded-2xl rounded-bl-md border px-3.5 py-2.5 text-[14px] leading-snug">
          <p className="text-ink">Here is your sign-in link. It works once, for 15 minutes. Don&apos;t share it with anyone:</p>
          <p className="text-leaf mt-1.5 truncate font-medium underline underline-offset-2">https://…/signin#••••••••</p>
        </div>
        <div className="bg-surface border-line mt-2 rounded-2xl border p-3.5">
          <p className="text-ink text-[14px] font-semibold">Open your Ọjà profile</p>
          <p className="text-ink-mute mt-0.5 text-[12.5px]">This browser stays signed in for 30 days.</p>
          <span className="bg-lime text-lime-ink mt-3 inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[13px] font-semibold">
            Continue <ArrowRight size={14} />
          </span>
        </div>
      </div>
    </figure>
  );
}

export function Cmd({ children }: { children: React.ReactNode }) {
  return <code className="bg-surface-2 text-ink rounded-md px-1.5 py-0.5 font-mono text-[0.92em]">{children}</code>;
}

"use client";

import { useActionState, useEffect, useState } from "react";
import { ArrowRight, Send } from "lucide-react";
import { redeem } from "@/app/me/actions";
import type { FormState } from "@/lib/account";

/**
 * The bot sends https://…/signin#<token>. The token sits in the fragment, so it never reaches
 * a server log or a link-preview fetch; it is read here, cleared from the address bar, and
 * only exchanged when the person presses Continue.
 */
export function SignIn({ bot }: { bot?: string }) {
  const [token, setToken] = useState<string | null | undefined>(undefined);
  const [state, action, pending] = useActionState<FormState, FormData>(redeem, null);

  useEffect(() => {
    const t = window.location.hash.slice(1);
    setToken(/^[\w-]{20,200}$/.test(t) ? t : null);
    if (t) history.replaceState(null, "", window.location.pathname);
  }, []);

  if (token === undefined) return <div className="card h-56 animate-pulse" aria-busy />;

  if (token === null) {
    return (
      <div className="card p-7">
        <h1 className="text-ink text-[26px] leading-tight font-semibold tracking-[-0.02em]">Sign in from Telegram</h1>
        <p className="text-ink-mute mt-3 text-[15px] leading-relaxed">
          Ọjà has no passwords. Your Telegram account is your sign-in. Send <Cmd>/web</Cmd> to the bot and tap the link it sends you. Each link
          works once, for 15 minutes.
        </p>
        {bot && <BotButton bot={bot} />}
      </div>
    );
  }

  return (
    <form action={action} className="card p-7">
      <input type="hidden" name="token" value={token} />
      <h1 className="text-ink text-[26px] leading-tight font-semibold tracking-[-0.02em]">Open your Ọjà profile</h1>
      <p className="text-ink-mute mt-3 text-[15px] leading-relaxed">
        You&apos;re signing in with the link the bot sent you. This browser stays signed in for 30 days, or until you sign out.
      </p>
      {state?.error ? (
        <>
          <p role="alert" className="bg-alert-soft text-alert mt-5 rounded-2xl px-4 py-3 text-[14px] leading-snug">
            {state.error}
          </p>
          {bot && <BotButton bot={bot} />}
        </>
      ) : (
        <button
          type="submit"
          disabled={pending}
          className="bg-lime text-lime-ink hover:bg-lime-2 mt-6 inline-flex items-center gap-2 rounded-full px-5 py-3 text-[15px] font-semibold transition-colors disabled:opacity-60"
        >
          {pending ? "Signing in…" : "Continue"} <ArrowRight size={17} />
        </button>
      )}
    </form>
  );
}

export function Cmd({ children }: { children: React.ReactNode }) {
  return <code className="bg-surface-2 text-ink rounded-md px-1.5 py-0.5 font-mono text-[0.92em]">{children}</code>;
}

function BotButton({ bot }: { bot: string }) {
  return (
    <a
      href={`https://t.me/${bot}`}
      className="bg-ink mt-6 inline-flex items-center gap-2 rounded-full px-5 py-3 text-[15px] font-semibold text-white transition-opacity hover:opacity-90"
    >
      <Send size={16} /> Open the bot
    </a>
  );
}

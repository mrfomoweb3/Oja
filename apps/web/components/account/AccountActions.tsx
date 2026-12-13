"use client";

import { useActionState, useState } from "react";
import { LogOut, Trash2 } from "lucide-react";
import { deleteAccount, signOut } from "@/app/me/actions";
import type { FormState } from "@/lib/account";

export function SignOutButton() {
  return (
    <form action={signOut}>
      <button
        type="submit"
        className="border-line-strong text-ink hover:bg-surface inline-flex items-center gap-2 rounded-full border px-4 py-2.5 text-[14px] font-medium transition-colors"
      >
        <LogOut size={16} /> Sign out
      </button>
    </form>
  );
}

export function DeleteAccount() {
  const [open, setOpen] = useState(false);
  const [state, action, pending] = useActionState<FormState, FormData>(deleteAccount, null);
  return (
    <section aria-labelledby="delete" className="card p-6">
      <h2 id="delete" className="text-ink flex items-center gap-2 text-[17px] font-semibold">
        <Trash2 size={18} className="text-alert" /> Delete your data
      </h2>
      <p className="text-ink-mute mt-2 text-[14px] leading-snug">
        Removes your profile, messages, voice notes, markets and Deal Sheets, and signs out every browser. It can&apos;t be undone. You can also
        send /delete to the bot.
      </p>
      {!open ? (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="border-alert/40 text-alert hover:bg-alert-soft mt-4 rounded-full border px-4 py-2 text-[14px] font-medium transition-colors"
        >
          Delete everything…
        </button>
      ) : (
        <form action={action} className="mt-4 grid gap-3">
          <label className="grid gap-1.5 text-[14px]">
            <span className="text-ink font-medium">Type DELETE to confirm</span>
            <input
              name="confirm"
              autoComplete="off"
              autoCapitalize="characters"
              spellCheck={false}
              className="bg-surface border-line-strong focus:border-alert focus:ring-alert/15 rounded-xl border px-3.5 py-2.5 text-[15px] outline-none focus:ring-4"
            />
          </label>
          {state?.error && (
            <p role="alert" className="text-alert text-[13.5px]">
              {state.error}
            </p>
          )}
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={pending}
              className="bg-alert rounded-full px-4 py-2 text-[14px] font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-60"
            >
              {pending ? "Deleting…" : "Delete my data"}
            </button>
            <button type="button" onClick={() => setOpen(false)} className="text-ink-mute hover:text-ink rounded-full px-3 py-2 text-[14px]">
              Cancel
            </button>
          </div>
        </form>
      )}
    </section>
  );
}

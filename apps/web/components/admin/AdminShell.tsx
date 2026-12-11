"use client";

import Link from "next/link";
import { useState } from "react";
import { useAdminToken } from "@/lib/admin";

/** Gate for the admin pages: asks for the bearer token once per tab. */
export function AdminShell({ children }: { children: (token: string, signOut: () => void) => React.ReactNode }) {
  const { token, setToken, ready } = useAdminToken();
  const [draft, setDraft] = useState("");
  if (!ready) return null;
  if (!token) {
    return (
      <main className="grid min-h-dvh place-items-center px-6">
        <form
          className="paper torn-bottom w-full max-w-sm px-6 pt-5 pb-8"
          onSubmit={(e) => {
            e.preventDefault();
            if (draft.trim()) setToken(draft.trim());
          }}
        >
          <h1 className="text-xl font-bold">Ọjà admin</h1>
          <p className="text-ink-mute mt-1 text-[14px]">Paste the admin token. It stays in this tab only.</p>
          <label htmlFor="tok" className="print mt-5 block text-[11px] font-bold tracking-wide uppercase">
            Admin token
          </label>
          <input
            id="tok"
            type="password"
            autoComplete="off"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            className="border-ink/30 focus:border-lead mt-1 w-full rounded-[3px] border bg-white/60 px-3 py-2 outline-none"
          />
          <button type="submit" className="bg-lead hover:bg-lead-2 mt-4 w-full rounded-[3px] px-4 py-2 font-semibold text-white">
            Open admin
          </button>
        </form>
      </main>
    );
  }
  return (
    <div className="mx-auto max-w-6xl px-5 py-5 lg:px-8">
      <nav className="mb-6 flex items-center justify-between">
        <Link href="/admin" className="flex items-baseline gap-2.5">
          <span className="text-[22px] font-extrabold tracking-tight">Ọjà</span>
          <span className="text-counter-mute text-[13px]">admin</span>
        </Link>
        <button type="button" onClick={() => setToken(null)} className="text-counter-mute hover:text-counter-ink text-[13px]">
          Sign out
        </button>
      </nav>
      {children(token, () => setToken(null))}
    </div>
  );
}

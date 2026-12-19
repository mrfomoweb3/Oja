"use client";

import Link from "next/link";
import { useState } from "react";
import { useAdminToken } from "@/lib/admin";
import { LogoMark, Wordmark } from "@/components/site/Brand";

/** Gate for the admin pages: asks for the bearer token once per tab. */
export function AdminShell({ children }: { children: (token: string, signOut: () => void) => React.ReactNode }) {
  const { token, setToken, ready } = useAdminToken();
  const [draft, setDraft] = useState("");
  if (!ready) return null;
  if (!token) {
    return (
      <main className="grid min-h-dvh place-items-center px-6">
        <form
          className="card w-full max-w-sm p-6"
          onSubmit={(e) => {
            e.preventDefault();
            if (draft.trim()) setToken(draft.trim());
          }}
        >
          <LogoMark size={40} />
          <h1 className="mt-4 text-xl font-semibold">Ọjà admin</h1>
          <p className="text-ink-mute mt-1 text-[14px]">Paste the admin token. It stays in this tab only.</p>
          <label htmlFor="tok" className="mt-5 block text-[13px] font-medium">
            Admin token
          </label>
          <input
            id="tok"
            type="password"
            autoComplete="off"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            className="border-line-strong focus:border-leaf bg-surface mt-1.5 w-full rounded-xl border px-3 py-2.5 outline-none"
          />
          <button type="submit" className="bg-leaf hover:bg-leaf-2 mt-4 w-full rounded-full px-4 py-2.5 font-semibold text-white">
            Open admin
          </button>
        </form>
      </main>
    );
  }
  return (
    <div className="mx-auto max-w-6xl px-5 py-5 lg:px-8">
      <nav className="mb-6 flex items-center justify-between">
        <Link href="/admin">
          <Wordmark size={32} label="admin" />
        </Link>
        <button type="button" onClick={() => setToken(null)} className="bg-surface border-line text-ink-mute hover:text-ink hover:border-line-strong rounded-full border px-3.5 py-1.5 text-[13px] font-medium transition-colors">
          Sign out
        </button>
      </nav>
      {children(token, () => setToken(null))}
    </div>
  );
}

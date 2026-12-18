"use client";

import Link from "next/link";
import { useEffect } from "react";
import { Wordmark } from "@/components/site/Brand";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <main className="min-h-svh">
      <div className="mx-auto max-w-md px-5 pt-10 pb-24">
        <Link href="/" aria-label="Ọjà home">
          <Wordmark />
        </Link>
        <div className="card mt-14 p-7">
          <h1 className="text-ink text-[26px] leading-tight font-semibold tracking-[-0.02em]">Something went wrong</h1>
          <p className="text-ink-mute mt-3 text-[15px] leading-relaxed">
            This page hit a problem. Nothing you sent was lost. Try again, and if it keeps happening, come back in a few minutes.
          </p>
          {error.digest && <p className="text-ink-faint mt-3 font-mono text-[12px]">Reference: {error.digest}</p>}
          <div className="mt-6 flex flex-wrap gap-3">
            <button onClick={reset} className="bg-ink rounded-full px-5 py-3 text-[15px] font-semibold text-white hover:opacity-90">
              Try again
            </button>
            <Link href="/" className="border-line-strong text-ink rounded-full border px-5 py-3 text-[15px] font-medium hover:bg-surface">
              Go home
            </Link>
          </div>
        </div>
      </div>
    </main>
  );
}

import Link from "next/link";
import { SiteHeader } from "@/components/site/SiteHeader";

export default function NotFound() {
  return (
    <main className="min-h-svh">
      <SiteHeader />
      <div className="mx-auto max-w-md px-5 pt-20 pb-24">
        <div className="card p-7">
          <p className="num text-ink-faint text-[14px]">404</p>
          <h1 className="text-ink mt-2 text-[26px] leading-tight font-semibold tracking-[-0.02em]">This page isn&apos;t here</h1>
          <p className="text-ink-mute mt-3 text-[15px] leading-relaxed">
            The link may be mistyped, or the market it pointed to has been deleted. Board links only work with the code the farmer shared.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href="/" className="bg-ink rounded-full px-5 py-3 text-[15px] font-semibold text-white hover:opacity-90">
              Go home
            </Link>
            <Link href="/live/demo" className="border-line-strong text-ink rounded-full border px-5 py-3 text-[15px] font-medium hover:bg-surface">
              Watch a recorded market
            </Link>
          </div>
        </div>
      </div>
    </main>
  );
}

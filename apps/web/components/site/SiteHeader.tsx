import Link from "next/link";
import { UserRound } from "lucide-react";
import { Wordmark } from "./Brand";

const NAV = [
  { href: "/", label: "Home" },
  { href: "/#how", label: "How it works" },
  { href: "/live/demo", label: "Live board" },
  { href: "/join", label: "Sign up" },
];

/** The header for the light inner pages (sign up, profile, sign in). */
export function SiteHeader({ current }: { current?: "/join" | "/me" }) {
  return (
    <header className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-5 pt-5 lg:px-8">
      <Link href="/" aria-label="Ọjà home">
        <Wordmark />
      </Link>
      <nav aria-label="Main" className="bg-surface border-line hidden items-center gap-1 rounded-full border p-1 md:flex">
        {NAV.map((n) =>
          n.href === current ? (
            <span key={n.href} aria-current="page" className="bg-ink rounded-full px-3.5 py-1.5 text-[14px] font-medium text-white">
              {n.label}
            </span>
          ) : (
            <Link key={n.href} href={n.href} className="text-ink-mute hover:bg-surface-2 hover:text-ink rounded-full px-3.5 py-1.5 text-[14px] transition-colors">
              {n.label}
            </Link>
          ),
        )}
      </nav>
      <Link
        href="/me"
        aria-current={current === "/me" ? "page" : undefined}
        className={`inline-flex items-center gap-2 rounded-full border px-4 py-2.5 text-[14px] font-semibold transition-colors ${
          current === "/me"
            ? "bg-ink border-ink text-white"
            : "bg-surface border-line text-ink hover:border-line-strong shadow-[var(--shadow-card)]"
        }`}
      >
        <UserRound size={16} className={current === "/me" ? "text-lime" : "text-leaf"} /> Your profile
      </Link>
    </header>
  );
}

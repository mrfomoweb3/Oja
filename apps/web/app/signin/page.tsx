import type { Metadata } from "next";
import { SiteHeader } from "@/components/site/SiteHeader";
import { SignIn } from "@/components/account/SignIn";

export const metadata: Metadata = {
  title: "Sign in · Ọjà",
  robots: { index: false },
  referrer: "no-referrer",
};

export default function SignInPage() {
  return (
    <main className="min-h-svh">
      <SiteHeader />
      <div className="mx-auto max-w-md px-5 pt-16 pb-24">
        <SignIn bot={process.env.NEXT_PUBLIC_TELEGRAM_BOT} />
      </div>
    </main>
  );
}

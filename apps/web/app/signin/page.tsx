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
      <div className="px-5 pb-24">
        <SignIn bot={process.env.NEXT_PUBLIC_TELEGRAM_BOT} />
      </div>
    </main>
  );
}

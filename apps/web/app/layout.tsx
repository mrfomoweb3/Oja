import type { Metadata } from "next";
import { Noto_Sans, Noto_Serif_Display } from "next/font/google";
import "./globals.css";

// Noto covers every Yoruba, Igbo and Hausa letter (ẹ ọ ṣ ụ ị ṅ ɓ ɗ ƙ) and the combining tone marks.
const sans = Noto_Sans({ variable: "--font-noto-sans", subsets: ["latin", "latin-ext"], weight: ["400", "500", "600", "700"] });
// The italic second line of each headline.
const serif = Noto_Serif_Display({ variable: "--font-noto-serif", subsets: ["latin", "latin-ext"], weight: ["400"], style: ["italic"] });

export const metadata: Metadata = {
  title: "Ọjà · one agent that haggles for you, in your language",
  description:
    "A farmer sends one voice note in Hausa, Yoruba, Igbo, Pidgin or English. Ọjà negotiates with every matching buyer at once and closes the best deal within the farmer's rules.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    // suppressHydrationWarning: browser extensions (Grammarly and others) add attributes to <html> and
    // <body> before React loads. This ignores attribute differences on these two tags only, not their children.
    <html lang="en" className={`${sans.variable} ${serif.variable}`} suppressHydrationWarning>
      <body className="antialiased" suppressHydrationWarning>
        {children}
      </body>
    </html>
  );
}

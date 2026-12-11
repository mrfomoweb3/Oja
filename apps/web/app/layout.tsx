import type { Metadata } from "next";
import { Noto_Sans, Noto_Sans_Mono } from "next/font/google";
import "./globals.css";

// Noto covers every Yoruba, Igbo and Hausa letter (ẹ ọ ṣ ụ ị ṅ ɓ ɗ ƙ) and the combining tone marks.
const sans = Noto_Sans({ variable: "--font-noto-sans", subsets: ["latin", "latin-ext"], weight: ["400", "500", "600", "700", "800"] });
const mono = Noto_Sans_Mono({ variable: "--font-noto-mono", subsets: ["latin", "latin-ext"], weight: ["400", "500", "700"] });

export const metadata: Metadata = {
  title: "Ọjà · one agent that haggles for you, in your language",
  description:
    "A farmer sends one voice note in Hausa, Yoruba, Igbo, Pidgin or English. Ọjà negotiates with every matching buyer at once and closes the best deal within the farmer's rules.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable}`}>
      <body className="antialiased">{children}</body>
    </html>
  );
}

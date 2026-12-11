import type { Metadata } from "next";
import { ReplayBoard } from "@/components/board/ReplayBoard";

export const metadata: Metadata = {
  title: "Ọjà live board · recorded replay (simulated buyers)",
  description: "A recorded run of Ọjà negotiating with six simulated buyers in five Nigerian languages.",
};

export default function DemoBoard() {
  return (
    <main>
      <ReplayBoard />
    </main>
  );
}

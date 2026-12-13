"use client";

import { use } from "react";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { LiveBoard } from "@/components/board/LiveBoard";
import { useCountdown, useLiveBoard, type Conn } from "@/lib/useBoard";
import { API_BASE } from "@/lib/format";

const CONN_TEXT: Record<Conn, string> = {
  connecting: "Connecting…",
  live: "Live",
  reconnecting: "Reconnecting…",
  error: "Offline",
};

function Board({ listingId }: { listingId: string }) {
  const token = useSearchParams().get("t");
  const { board, conn, error } = useLiveBoard(listingId, token);
  const remaining = useCountdown(board?.listing.deadline_at);

  if (error && !board) {
    return (
      <main className="grid min-h-dvh place-items-center px-6">
        <div className="paper torn-bottom max-w-md px-6 pt-5">
          <h1 className="text-xl font-bold">This board can&rsquo;t be opened</h1>
          <p className="text-ink-mute mt-2 pb-6">{error}</p>
        </div>
      </main>
    );
  }
  if (!board) {
    return (
      <main className="text-counter-mute grid min-h-dvh place-items-center" aria-busy>
        Opening the market…
      </main>
    );
  }
  const q = `?t=${encodeURIComponent(token ?? "")}`;
  const status = (
    <span className="print text-counter-mute flex items-center gap-2 text-[12px]" role="status">
      <span
        aria-hidden
        className={`size-2 rounded-full ${conn === "live" ? "bg-counter-ink" : conn === "error" ? "border-counter-mute border bg-transparent" : "bg-counter-mute"}`}
      />
      {CONN_TEXT[conn]}
    </span>
  );
  return (
    <main>
      <LiveBoard
        board={board}
        remaining={remaining}
        audioUrl={board.listing.source?.has_audio ? `${API_BASE}/api/listings/${listingId}/source-audio${q}` : null}
        dealSheetUrl={board.deal?.has_sheet ? `${API_BASE}/api/listings/${listingId}/deal-sheet.png${q}` : null}
        status={status}
      />
    </main>
  );
}

export default function LivePage({ params }: { params: Promise<{ listingId: string }> }) {
  const { listingId } = use(params);
  return (
    <Suspense fallback={null}>
      <Board listingId={listingId} />
    </Suspense>
  );
}

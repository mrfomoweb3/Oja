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
        <div className="card max-w-md p-6">
          <h1 className="text-xl font-semibold">This board can&rsquo;t be opened</h1>
          <p className="text-ink-mute mt-2">{error}</p>
        </div>
      </main>
    );
  }
  if (!board) {
    return (
      <main className="text-ink-mute grid min-h-dvh place-items-center" aria-busy>
        Opening the market…
      </main>
    );
  }
  const q = `?t=${encodeURIComponent(token ?? "")}`;
  const status = (
    <span className="num text-ink-mute flex items-center gap-2 text-[12px]" role="status">
      <span
        aria-hidden
        className={`size-2 rounded-full ${conn === "live" ? "bg-lime-2" : conn === "error" ? "border-line-strong border bg-transparent" : "bg-line-strong"}`}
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

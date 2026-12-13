"use client";

import { useEffect, useState } from "react";
import { Pause, Play, SkipBack, SkipForward } from "lucide-react";
import { useReplay, type ReplayFrame } from "@/lib/useBoard";
import { LiveBoard } from "./LiveBoard";

interface Replay {
  simulated: boolean;
  note: string;
  frames: ReplayFrame[];
}

/** Plays back a recorded engine run (public/demo/replay.json). Always labelled as a simulated replay. */
export function ReplayBoard({ compact }: { compact?: boolean }) {
  const [data, setData] = useState<Replay | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    fetch("/demo/replay.json")
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then(setData)
      .catch(() => setFailed(true));
  }, []);
  const { frame, index, setIndex, playing, setPlaying, count } = useReplay(data?.frames ?? null);
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const m = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(m.matches);
    if (m.matches) setPlaying(false);
  }, [setPlaying]);
  // ?step=N opens the replay paused on step N (for screenshots and rehearsals).
  useEffect(() => {
    if (!data || compact) return;
    const n = Number(new URLSearchParams(window.location.search).get("step"));
    if (n >= 1) {
      setIndex(Math.min(data.frames.length, n) - 1);
      setPlaying(false);
    }
  }, [data, compact, setIndex, setPlaying]);

  if (failed) return <p className="text-ink-mute p-8">The recorded replay could not be loaded.</p>;
  if (!frame) return <p className="text-ink-mute p-8" aria-busy>Loading the replay…</p>;

  // The recording ran on a 3-minute demo clock, compressed here: tie the stub to frame position.
  const activeFrames = data!.frames.filter((f) => f.board.listing.status === "active").length;
  const remaining = frame.board.listing.status === "active" ? Math.round(180 * (1 - index / Math.max(1, activeFrames))) : null;

  const controls = (
    <div className="bg-surface border-line flex items-center gap-1 rounded-full border p-1">
      <span className="text-ink-mute num px-2 text-[12px] sm:hidden" aria-hidden>
        {index + 1}/{count}
      </span>
      <span className="text-ink-mute num hidden px-2 text-[12px] sm:inline">
        Recorded replay · {index + 1}/{count}
      </span>
      <CtlButton label="Previous step" onClick={() => setIndex(Math.max(0, index - 1))}>
        <SkipBack size={15} />
      </CtlButton>
      <CtlButton primary label={playing ? "Pause the replay" : "Play the replay"} onClick={() => setPlaying(!playing)}>
        {playing ? <Pause size={15} /> : <Play size={15} />}
      </CtlButton>
      <CtlButton label="Next step" onClick={() => setIndex(Math.min(count - 1, index + 1))}>
        <SkipForward size={15} />
      </CtlButton>
    </div>
  );

  return (
    <div>
      <LiveBoard
        board={frame.board}
        remaining={remaining}
        audioUrl={null}
        dealSheetUrl="/demo/deal-sheet.png"
        status={controls}
        compact={compact}
      />
      <p
        className={`text-ink-mute text-[12.5px] leading-relaxed ${compact ? "mt-4 px-1" : "mx-auto max-w-[96rem] px-4 pb-5 sm:px-6 lg:px-9"}`}
        aria-live={reduced ? "off" : "polite"}
      >
        Step {index + 1}: {frame.label}. {data!.note} Buyers are scripted; every reply, guard and price came from the real engine.
      </p>
    </div>
  );
}

function CtlButton({ label, onClick, children, primary }: { label: string; onClick: () => void; children: React.ReactNode; primary?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      className={`grid size-8 place-items-center rounded-full transition-colors ${primary ? "bg-lime text-lime-ink hover:bg-lime-2" : "text-ink hover:bg-surface-2"}`}
    >
      {children}
    </button>
  );
}

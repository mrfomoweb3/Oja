"use client";

import { useEffect, useRef, useState } from "react";
import { API_BASE } from "./format";
import type { Board } from "./types";

export type Conn = "connecting" | "live" | "reconnecting" | "error";

/** Snapshot over REST, then live updates over SSE (spec §12). EventSource reconnects on its own. */
export function useLiveBoard(listingId: string, token: string | null) {
  const [board, setBoard] = useState<Board | null>(null);
  const [conn, setConn] = useState<Conn>("connecting");
  const [error, setError] = useState<string | null>(null);
  const [lastEvent, setLastEvent] = useState<string>("snapshot");

  useEffect(() => {
    if (!token) {
      setConn("error");
      setError("This board link is missing its share token.");
      return;
    }
    const q = `?t=${encodeURIComponent(token)}`;
    let closed = false;
    fetch(`${API_BASE}/api/listings/${listingId}${q}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(r.status === 404 ? "This board link is not valid or has expired." : `The server answered ${r.status}.`);
        return (await r.json()) as Board;
      })
      .then((b) => !closed && setBoard(b))
      .catch((e: Error) => {
        if (!closed) {
          setConn("error");
          setError(e.message);
        }
      });
    const es = new EventSource(`${API_BASE}/api/listings/${listingId}/stream${q}`);
    const onEvent = (ev: MessageEvent) => {
      setBoard(JSON.parse(ev.data) as Board);
      setLastEvent(ev.type);
      setConn("live");
    };
    for (const t of ["snapshot", "thread_opened", "message", "offer", "status", "best_changed", "deal_closed", "released"]) {
      es.addEventListener(t, onEvent as EventListener);
    }
    es.onerror = () => setConn((c) => (c === "error" ? c : "reconnecting"));
    return () => {
      closed = true;
      es.close();
    };
  }, [listingId, token]);

  return { board, conn, error, lastEvent };
}

export interface ReplayFrame {
  label: string;
  board: Board;
}

/** Steps through a recorded engine run. Pauses on the last frame, then loops. */
export function useReplay(frames: ReplayFrame[] | null, stepMs = 2200, holdMs = 9000) {
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(true);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => {
    if (!frames || !playing) return;
    const last = i >= frames.length - 1;
    timer.current = setTimeout(() => setI(last ? 0 : i + 1), last ? holdMs : stepMs);
    return () => {
      if (timer.current) clearTimeout(timer.current);
    };
  }, [frames, i, playing, stepMs, holdMs]);
  return { frame: frames?.[i] ?? null, index: i, setIndex: setI, playing, setPlaying, count: frames?.length ?? 0 };
}

/** Seconds left until `deadline`, ticking once a second. */
export function useCountdown(deadline: string | null | undefined) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  if (!deadline) return null;
  return Math.max(0, (Date.parse(deadline) - now) / 1000);
}

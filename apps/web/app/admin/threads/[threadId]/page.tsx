"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useState } from "react";
import { ArrowLeft, Volume2 } from "lucide-react";
import { AdminShell } from "@/components/admin/AdminShell";
import { AdminError, adminFetch, type AdminThread } from "@/lib/admin";
import { LANG_NAME, naira } from "@/lib/format";
import type { Lang } from "@/lib/types";

export default function ThreadPage({ params }: { params: Promise<{ threadId: string }> }) {
  const { threadId } = use(params);
  return <AdminShell>{(token, signOut) => <Thread id={threadId} token={token} signOut={signOut} />}</AdminShell>;
}

function Thread({ id, token, signOut }: { id: string; token: string; signOut: () => void }) {
  const [t, setT] = useState<AdminThread | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const fail = useCallback(
    (e: unknown) => {
      if (e instanceof AdminError && e.status === 401) signOut();
      setError(e instanceof Error ? e.message : String(e));
    },
    [signOut],
  );
  const load = useCallback(() => {
    adminFetch<AdminThread>(token, `/api/threads/${id}`).then(setT).catch(fail);
  }, [id, token, fail]);
  useEffect(load, [load]);

  const act = async (path: string, body: object) => {
    setBusy(true);
    try {
      await adminFetch(token, path, { method: "POST", body: JSON.stringify(body) });
      load();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };

  const play = async (messageId: string) => {
    try {
      const blob = await adminFetch<Blob>(token, `/api/messages/${messageId}/audio`);
      const url = URL.createObjectURL(blob);
      const a = new Audio(url);
      a.onended = () => URL.revokeObjectURL(url);
      await a.play();
    } catch (e) {
      fail(e);
    }
  };

  if (!t) return <p className="text-ink-mute">{error ?? "Loading…"}</p>;
  const langName = LANG_NAME[t.buyer.lang as Lang] ?? t.buyer.lang;

  return (
    <main>
      <Link href="/admin" className="text-ink-mute hover:text-ink inline-flex items-center gap-1.5 text-[13px]">
        <ArrowLeft size={14} /> Markets
      </Link>
      <header className="mt-3 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-[-0.03em]">
            {t.alias}
            {t.buyer.first_name ? <span className="text-ink-mute font-semibold"> · {t.buyer.first_name}</span> : null}
          </h1>
          <p className="text-ink-mute num mt-1 text-[13px]">
            {langName} · {t.buyer.state ?? "no state"} · {t.status} · {t.rounds} rounds · {t.hostile_count} hostile
            {t.simulated ? " · simulated" : ""}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => act(`/api/threads/${t.id}/pause`, { paused: !t.paused })}
            className={`rounded-full px-4 py-2 text-[14px] font-semibold disabled:opacity-50 ${
              t.paused ? "bg-leaf hover:bg-leaf-2 text-white" : "bg-alert text-white hover:brightness-110"
            }`}
          >
            {t.paused ? "Resume the agent" : "Pause the agent"}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => act(`/api/admin/users/${t.buyer.id}/block`, { blocked: !t.buyer.blocked })}
            className="border-line hover:bg-surface-2 rounded-full border px-4 py-2 text-[14px] disabled:opacity-50"
          >
            {t.buyer.blocked ? "Unblock buyer" : "Block buyer"}
          </button>
        </div>
      </header>
      {t.paused && (
        <p className="bg-alert-soft border-alert/30 text-alert mt-4 rounded-xl border px-3 py-2 text-[14px]">
          Paused: the guards refuse every message Ọjà tries to send on this thread.
        </p>
      )}
      {error && (
        <p role="alert" className="mt-3 text-[14px] text-alert">
          {error}
        </p>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <section aria-label="Transcript" className="card p-5">
          <h2 className="text-[16px] font-semibold tracking-[-0.01em]">Transcript</h2>
          {t.messages.length === 0 && <p className="text-ink-mute mt-2 text-[14px]">No messages in this conversation yet.</p>}
          <ol className="mt-3 flex flex-col gap-4">
            {t.messages.map((m) => (
              <li key={m.id} className={`rounded-2xl px-3.5 py-2.5 ${m.dir === "out" ? "bg-surface-2 ml-6" : "border-line mr-6 border"}`}>
                <p className="text-ink-faint text-[11.5px] font-medium">
                  {m.dir === "out" ? "Ọjà" : "Buyer"} · {m.lang ?? "?"} · {new Date(m.at).toLocaleTimeString()}
                  {m.act ? ` · ${m.act}` : ""}
                  {m.intent ? ` · ${m.intent}` : ""}
                  {m.simulated ? " · simulated" : ""}
                </p>
                <p lang={m.lang ?? undefined} className="mt-0.5 [overflow-wrap:anywhere]">
                  {m.tonemarked ?? m.text}
                </p>
                {m.gloss && m.lang !== "en" && <p className="text-ink-mute mt-0.5 text-[13.5px] italic">{m.gloss}</p>}
                {m.has_audio && (
                  <button type="button" onClick={() => play(m.id)} className="text-leaf mt-1 inline-flex items-center gap-1 text-[13px] font-semibold">
                    <Volume2 size={14} /> Play voice
                  </button>
                )}
              </li>
            ))}
          </ol>
        </section>
        <div className="flex flex-col gap-6">
          <section aria-label="Offers ledger" className="card p-4">
            <h2 className="text-[16px] font-semibold tracking-[-0.01em]">Offers ledger</h2>
            {t.offers.length === 0 ? (
              <p className="text-ink-mute mt-2 text-[13px]">No offers yet.</p>
            ) : (
              <ol className="mt-2 flex flex-col gap-1">
                {t.offers.map((o) => (
                  <li key={o.id} className="num flex justify-between gap-3 text-[13px]">
                    <span className="text-ink-mute">{o.by === "counterparty" ? "buyer" : o.by}</span>
                    <span className={o.by === "counterparty" ? "font-semibold" : ""}>{naira(o.amount_ngn)}</span>
                  </li>
                ))}
              </ol>
            )}
          </section>
          <section aria-label="Decisions" className="card p-4">
            <h2 className="text-[16px] font-semibold tracking-[-0.01em]">Decisions</h2>
            {t.events.length === 0 && <p className="text-ink-mute mt-2 text-[13px]">No decisions logged for this buyer yet.</p>}
            <ol className="mt-2 flex flex-col gap-1.5">
              {t.events.map((e) => (
                <li key={e.id} className={`text-[12.5px] leading-snug ${e.node === "guard_blocked" ? "text-alert font-semibold" : ""}`}>
                  <details>
                    <summary className="cursor-pointer">{e.text}</summary>
                    <pre className="num text-ink-mute mt-1 overflow-x-auto text-[11px] whitespace-pre-wrap">
                      {JSON.stringify(e.decision, null, 1)}
                      {e.cost_usd != null ? `\ncost $${e.cost_usd.toFixed(4)}` : ""}
                    </pre>
                  </details>
                </li>
              ))}
            </ol>
          </section>
        </div>
      </div>
    </main>
  );
}

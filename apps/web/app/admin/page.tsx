"use client";

import Link from "next/link";
import { Fragment, useCallback, useEffect, useState } from "react";
import { ExternalLink } from "lucide-react";
import { AdminShell } from "@/components/admin/AdminShell";
import { AdminError, adminFetch, type AdminListing, type AdminThreadRow } from "@/lib/admin";
import { naira } from "@/lib/format";

export default function AdminPage() {
  return <AdminShell>{(token, signOut) => <Listings token={token} signOut={signOut} />}</AdminShell>;
}

interface Metrics {
  [k: string]: unknown;
}

function Listings({ token, signOut }: { token: string; signOut: () => void }) {
  const [rows, setRows] = useState<AdminListing[] | null>(null);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [threads, setThreads] = useState<Record<string, AdminThreadRow[]>>({});
  const [busy, setBusy] = useState<string | null>(null);

  const fail = useCallback(
    (e: unknown) => {
      if (e instanceof AdminError && e.status === 401) signOut();
      setError(e instanceof Error ? e.message : String(e));
    },
    [signOut],
  );

  const load = useCallback(() => {
    adminFetch<AdminListing[]>(token, "/api/admin/listings").then(setRows).catch(fail);
    adminFetch<Metrics>(token, "/api/admin/metrics").then(setMetrics).catch(() => {});
  }, [token, fail]);
  useEffect(load, [load]);

  const toggle = (id: string) => {
    setOpen(open === id ? null : id);
    if (!threads[id]) {
      adminFetch<AdminThreadRow[]>(token, `/api/admin/listings/${id}/threads`)
        .then((t) => setThreads((s) => ({ ...s, [id]: t })))
        .catch(fail);
    }
  };

  const cancel = async (l: AdminListing) => {
    if (!confirm(`Cancel ${l.owner ?? "this"} listing? Every buyer is thanked and released.`)) return;
    setBusy(l.id);
    try {
      await adminFetch(token, `/api/listings/${l.id}/cancel`, { method: "POST" });
      load();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(null);
    }
  };

  return (
    <main>
      <h1 className="text-3xl font-bold tracking-tight">Listings</h1>
      {error && (
        <p role="alert" className="border-alert text-[#ffb4ab] mt-3 rounded-[3px] border px-3 py-2 text-[14px]">
          {error}
        </p>
      )}
      {metrics && <MetricsStrip m={metrics} />}
      {!rows ? (
        <p className="text-counter-mute mt-6">Loading…</p>
      ) : rows.length === 0 ? (
        <p className="text-counter-mute mt-6">No listings yet.</p>
      ) : (
        <div className="mt-6 overflow-x-auto">
          <table className="w-full border-collapse text-left text-[14px]">
            <thead className="text-counter-mute print text-[11px] tracking-wide uppercase">
              <tr className="border-counter-line border-b">
                <th className="py-2 pr-4 font-bold">Lot</th>
                <th className="py-2 pr-4 font-bold">Farmer</th>
                <th className="py-2 pr-4 font-bold">Floor</th>
                <th className="py-2 pr-4 font-bold">Buyers</th>
                <th className="py-2 pr-4 font-bold">Status</th>
                <th className="py-2 pr-4 font-bold">Deal</th>
                <th className="py-2 font-bold">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((l) => (
                <Fragment key={l.id}>
                  <tr className="border-counter-line hover:bg-counter-2 border-b">
                    <td className="py-2.5 pr-4">
                      <button type="button" onClick={() => toggle(l.id)} aria-expanded={open === l.id} className="text-left font-semibold hover:underline">
                        {l.quantity ?? "?"} {l.unit ?? ""} {l.commodity_id ?? "unknown"}
                      </button>
                      <span className="text-counter-mute block text-[12px]">{l.location ?? "no location"}</span>
                    </td>
                    <td className="py-2.5 pr-4">
                      {l.owner ?? "—"} <span className="text-counter-mute print text-[11px] uppercase">{l.owner_lang}</span>
                    </td>
                    <td className="print py-2.5 pr-4">{naira(l.floor_ngn)}</td>
                    <td className="print py-2.5 pr-4">{l.threads}</td>
                    <td className="print py-2.5 pr-4 text-[12px]">{l.status}</td>
                    <td className="print py-2.5 pr-4">{l.deal_price_ngn ? naira(l.deal_price_ngn) : "—"}</td>
                    <td className="py-2.5 whitespace-nowrap">
                      <Link
                        href={`/live/${l.id}?t=${encodeURIComponent(l.share_token)}`}
                        target="_blank"
                        className="text-counter-mute hover:text-counter-ink mr-4 inline-flex items-center gap-1 text-[13px]"
                      >
                        Board <ExternalLink size={13} />
                      </Link>
                      {!["closed_won", "cancelled"].includes(l.status) && (
                        <button
                          type="button"
                          disabled={busy === l.id}
                          onClick={() => cancel(l)}
                          className="text-[13px] text-[#ffb4ab] hover:underline disabled:opacity-50"
                        >
                          Cancel
                        </button>
                      )}
                    </td>
                  </tr>
                  {open === l.id && (
                    <tr className="border-counter-line border-b">
                      <td colSpan={7} className="bg-counter-2 px-4 py-3">
                        {!threads[l.id] ? (
                          <span className="text-counter-mute">Loading threads…</span>
                        ) : threads[l.id].length === 0 ? (
                          <span className="text-counter-mute">No buyers invited.</span>
                        ) : (
                          <ul className="flex flex-wrap gap-2">
                            {threads[l.id].map((t) => (
                              <li key={t.id}>
                                <Link
                                  href={`/admin/threads/${t.id}`}
                                  className="border-counter-line hover:border-counter-mute inline-flex gap-2 rounded-[3px] border px-2.5 py-1.5 text-[13px]"
                                >
                                  <span className="font-semibold">{t.alias}</span>
                                  <span className="print text-counter-mute">{t.status}</span>
                                  {t.best_offer_ngn ? <span className="print">{naira(t.best_offer_ngn)}</span> : null}
                                  {t.paused && <span className="print font-bold text-[#ffb4ab]">paused</span>}
                                </Link>
                              </li>
                            ))}
                          </ul>
                        )}
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}

function MetricsStrip({ m }: { m: Metrics }) {
  const entries = Object.entries(m).filter(([, v]) => typeof v === "number" || typeof v === "string");
  if (!entries.length) return null;
  return (
    <dl className="border-counter-line mt-4 flex flex-wrap gap-x-8 gap-y-2 border-y py-3">
      {entries.map(([k, v]) => (
        <div key={k}>
          <dt className="text-counter-mute print text-[11px] tracking-wide uppercase">{k.replaceAll("_", " ")}</dt>
          <dd className="print text-[17px] font-bold">{typeof v === "number" ? Math.round(v * 10) / 10 : String(v)}</dd>
        </div>
      ))}
    </dl>
  );
}

"use client";

import Link from "next/link";
import { Fragment, useCallback, useEffect, useState } from "react";
import { ExternalLink, RefreshCw, Trash2 } from "lucide-react";
import { Chip } from "@/components/site/Brand";
import { AdminShell } from "@/components/admin/AdminShell";
import { AdminError, adminFetch, type AdminListing, type AdminThreadRow } from "@/lib/admin";
import { naira, pct } from "@/lib/format";

export default function AdminPage() {
  return <AdminShell>{(token, signOut) => <Listings token={token} signOut={signOut} />}</AdminShell>;
}

interface Metrics {
  listings?: Record<string, number>;
  deals?: number;
  uplift_vs_first_offer_pct?: number | null;
  uplift_vs_floor_pct?: number | null;
  median_minutes_to_deal?: number | null;
  llm_cost_usd?: number;
  guard_blocks?: Record<string, number>;
}

const STATUS_LABEL: Record<string, string> = {
  draft: "Draft",
  awaiting_readback: "Waiting for farmer",
  active: "Bargaining",
  closing: "Closing",
  closed_won: "Sold",
  closed_no_deal: "No deal",
  cancelled: "Cancelled",
};
const OPEN = new Set(["draft", "awaiting_readback", "active", "closing"]);
const FILTERS: { id: string; label: string; match: (s: string) => boolean }[] = [
  { id: "all", label: "All", match: () => true },
  { id: "open", label: "Open", match: (s) => OPEN.has(s) },
  { id: "sold", label: "Sold", match: (s) => s === "closed_won" },
  { id: "no_deal", label: "No deal", match: (s) => s === "closed_no_deal" },
  { id: "cancelled", label: "Cancelled", match: (s) => s === "cancelled" },
];

function lotName(l: AdminListing) {
  const qty = l.quantity != null ? l.quantity.toLocaleString("en-NG") : "?";
  const what = l.commodity || l.commodity_id || "unknown item";
  return l.unit_label ? `${qty} ${l.unit_label} of ${what}` : `${qty} ${what}`;
}

function duration(minutes: number) {
  if (minutes < 60) return `${Math.round(minutes)} min`;
  if (minutes < 60 * 24) return `${Math.floor(minutes / 60)} h ${Math.round(minutes % 60)} min`;
  return `${Math.floor(minutes / 1440)} d ${Math.round((minutes % 1440) / 60)} h`;
}

const day = (iso: string) => new Date(iso).toLocaleDateString("en-NG", { day: "numeric", month: "short" });

function Listings({ token, signOut }: { token: string; signOut: () => void }) {
  const [rows, setRows] = useState<AdminListing[] | null>(null);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [threads, setThreads] = useState<Record<string, AdminThreadRow[]>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(false);

  const fail = useCallback(
    (e: unknown) => {
      if (e instanceof AdminError && e.status === 401) signOut();
      setError(e instanceof Error ? e.message : String(e));
    },
    [signOut],
  );

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([
      adminFetch<AdminListing[]>(token, "/api/admin/listings").then(setRows).catch(fail),
      adminFetch<Metrics>(token, "/api/admin/metrics").then(setMetrics).catch(() => {}),
    ]).finally(() => setLoading(false));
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
    if (!confirm(`Cancel ${l.owner ? `${l.owner}'s` : "this"} market (${lotName(l)})? Every buyer is thanked and released.`)) return;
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

  const remove = async (l: AdminListing) => {
    const live = OPEN.has(l.status) ? " It is still live: buyers are thanked and released first." : "";
    if (!confirm(`Delete ${l.owner ? `${l.owner}'s` : "this"} market (${lotName(l)}) for good? Its chats, offers, Deal Sheet and the deal price it added to /prices are removed.${live} Use this for test markets.`)) return;
    setBusy(`${l.id}:delete`);
    try {
      await adminFetch(token, `/api/admin/listings/${l.id}`, { method: "DELETE" });
      if (open === l.id) setOpen(null);
      load();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(null);
    }
  };

  const shown = rows?.filter((r) => (FILTERS.find((f) => f.id === filter) ?? FILTERS[0]).match(r.status));

  return (
    <main>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[2rem] leading-tight font-semibold tracking-[-0.03em]">Markets</h1>
          <p className="text-ink-mute mt-1 text-[14px]">Every listing, newest first. Open a row to see its buyers and pause one.</p>
        </div>
        <button
          type="button"
          onClick={load}
          disabled={loading}
          className="bg-surface border-line text-ink hover:border-line-strong inline-flex items-center gap-2 rounded-full border px-4 py-2 text-[13.5px] font-semibold transition-colors disabled:opacity-60"
        >
          <RefreshCw size={14} className={loading ? "animate-spin motion-reduce:animate-none" : ""} /> {loading ? "Refreshing…" : "Refresh"}
        </button>
      </div>
      {error && (
        <p role="alert" className="bg-alert-soft border-alert/30 text-alert mt-4 rounded-xl border px-3 py-2 text-[14px]">
          {error}
        </p>
      )}
      {metrics && <MetricsStrip m={metrics} />}

      <div className="mt-8 flex flex-wrap items-center gap-2" role="tablist" aria-label="Filter markets">
        {FILTERS.map((f) => {
          const n = rows?.filter((r) => f.match(r.status)).length ?? 0;
          const on = filter === f.id;
          return (
            <button
              key={f.id}
              type="button"
              role="tab"
              aria-selected={on}
              onClick={() => setFilter(f.id)}
              className={`inline-flex items-center gap-2 rounded-full px-3.5 py-1.5 text-[13.5px] font-medium transition-colors ${
                on ? "bg-ink text-white" : "bg-surface text-ink-mute hover:text-ink border-line border"
              }`}
            >
              {f.label}
              <span className={`num rounded-full px-1.5 text-[12px] ${on ? "bg-white/15" : "bg-surface-2"}`}>{n}</span>
            </button>
          );
        })}
      </div>

      {!rows ? (
        <div className="card mt-4 space-y-3 p-5" aria-busy>
          {[0, 1, 2].map((i) => (
            <div key={i} className="bg-surface-2 h-10 animate-pulse rounded-xl motion-reduce:animate-none" />
          ))}
        </div>
      ) : shown && shown.length === 0 ? (
        <div className="card mt-4 px-6 py-12 text-center">
          <p className="text-ink font-semibold">{rows.length === 0 ? "No markets yet" : "Nothing in this view"}</p>
          <p className="text-ink-mute mt-1 text-[14px]">
            {rows.length === 0 ? "A market appears here as soon as a farmer confirms a listing in Telegram." : "Try another filter."}
          </p>
        </div>
      ) : (
        <>
        <ul className="mt-4 grid gap-3 md:hidden">
          {shown!.map((l) => (
            <li key={l.id} className="card p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-semibold first-letter:uppercase">{lotName(l)}</p>
                  <p className="text-ink-faint mt-0.5 text-[12.5px]">
                    {[l.owner, l.location ?? "No location", day(l.created_at)].filter(Boolean).join(" · ")}
                  </p>
                </div>
                <Chip tone={l.status === "closed_won" ? "lime" : "plain"} dot={l.status === "closed_won" || OPEN.has(l.status)}>
                  {STATUS_LABEL[l.status] ?? l.status}
                </Chip>
              </div>
              <dl className="mt-3 grid grid-cols-3 gap-2 text-[13px]">
                <div>
                  <dt className="text-ink-mute text-[12px]">Floor</dt>
                  <dd className="num font-medium">{naira(l.floor_ngn)}</dd>
                </div>
                <div>
                  <dt className="text-ink-mute text-[12px]">Buyers</dt>
                  <dd className="num font-medium">{l.threads}</dd>
                </div>
                <div>
                  <dt className="text-ink-mute text-[12px]">Deal</dt>
                  <dd className="num font-semibold">{l.deal_price_ngn ? naira(l.deal_price_ngn) : "—"}</dd>
                </div>
              </dl>
              <div className="border-line mt-3 flex items-center gap-4 border-t pt-3 text-[13px] font-medium">
                <button type="button" onClick={() => toggle(l.id)} aria-expanded={open === l.id} className="text-ink hover:underline">
                  {open === l.id ? "Hide buyers" : "Buyers"}
                </button>
                <Link href={`/live/${l.id}?t=${encodeURIComponent(l.share_token)}`} target="_blank" className="text-ink-mute hover:text-ink inline-flex items-center gap-1">
                  Board <ExternalLink size={13} />
                </Link>
                {OPEN.has(l.status) && (
                  <button type="button" disabled={busy === l.id} onClick={() => cancel(l)} className="text-alert ml-auto hover:underline disabled:opacity-50">
                    {busy === l.id ? "Cancelling…" : "Cancel"}
                  </button>
                )}
                <button
                  type="button"
                  disabled={busy === `${l.id}:delete`}
                  onClick={() => remove(l)}
                  className={`text-ink-mute hover:text-alert inline-flex items-center gap-1 disabled:opacity-50 ${OPEN.has(l.status) ? "" : "ml-auto"}`}
                >
                  <Trash2 size={13} aria-hidden /> {busy === `${l.id}:delete` ? "Deleting…" : "Delete"}
                </button>
              </div>
              {open === l.id && (
                <ul className="mt-3 flex flex-wrap gap-2">
                  {!threads[l.id] ? (
                    <li className="text-ink-mute text-[13px]">Loading buyers…</li>
                  ) : threads[l.id].length === 0 ? (
                    <li className="text-ink-mute text-[13px]">No buyers were invited.</li>
                  ) : (
                    threads[l.id].map((t) => (
                      <li key={t.id}>
                        <Link href={`/admin/threads/${t.id}`} className="bg-surface-2 inline-flex items-center gap-2 rounded-xl px-3 py-2 text-[13px]">
                          <span className="font-semibold">{t.alias}</span>
                          <span className="text-ink-mute">{t.status.replaceAll("_", " ")}</span>
                          {t.best_offer_ngn ? <span className="num font-medium">{naira(t.best_offer_ngn)}</span> : null}
                          {t.paused && <span className="text-alert font-semibold">paused</span>}
                        </Link>
                      </li>
                    ))
                  )}
                </ul>
              )}
            </li>
          ))}
        </ul>
        <div className="card mt-4 hidden overflow-x-auto md:block">
          <table className="w-full min-w-[52rem] border-collapse text-left text-[14px]">
            <thead className="text-ink-mute text-[12.5px]">
              <tr className="border-line border-b">
                <th className="py-3 pr-4 pl-5 font-semibold">Market</th>
                <th className="py-3 pr-4 font-semibold">Farmer</th>
                <th className="py-3 pr-4 text-right font-semibold">Floor</th>
                <th className="py-3 pr-4 text-right font-semibold">Buyers</th>
                <th className="py-3 pr-4 font-semibold">Status</th>
                <th className="py-3 pr-4 text-right font-semibold">Deal</th>
                <th className="py-3 pr-5 font-semibold">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {shown!.map((l) => (
                <Fragment key={l.id}>
                  <tr className={`border-line border-b transition-colors last:border-0 ${open === l.id ? "bg-surface-2" : "hover:bg-surface-2/60"}`}>
                    <td className="py-3 pr-4 pl-5">
                      <button
                        type="button"
                        onClick={() => toggle(l.id)}
                        aria-expanded={open === l.id}
                        className="text-left font-semibold first-letter:uppercase hover:underline"
                      >
                        {lotName(l)}
                      </button>
                      <span className="text-ink-faint block text-[12.5px]">
                        {[l.location ?? "No location", day(l.created_at), l.mode === "buy" ? "shopper" : null].filter(Boolean).join(" · ")}
                      </span>
                    </td>
                    <td className="py-3 pr-4 whitespace-nowrap">
                      {l.owner ?? "—"}{" "}
                      <span className="bg-surface-2 text-ink-mute num ml-1 rounded-full px-1.5 py-px text-[11px] font-semibold uppercase">{l.owner_lang}</span>
                    </td>
                    <td className="num py-3 pr-4 text-right">{naira(l.floor_ngn)}</td>
                    <td className="num py-3 pr-4 text-right">{l.threads}</td>
                    <td className="py-3 pr-4">
                      <Chip tone={l.status === "closed_won" ? "lime" : "plain"} dot={l.status === "closed_won" || OPEN.has(l.status)}>
                        {STATUS_LABEL[l.status] ?? l.status}
                      </Chip>
                    </td>
                    <td className="num py-3 pr-4 text-right font-semibold">{l.deal_price_ngn ? naira(l.deal_price_ngn) : <span className="text-ink-faint font-normal">—</span>}</td>
                    <td className="py-3 pr-5 text-right whitespace-nowrap">
                      <Link
                        href={`/live/${l.id}?t=${encodeURIComponent(l.share_token)}`}
                        target="_blank"
                        className="text-ink-mute hover:text-ink inline-flex items-center gap-1 text-[13px] font-medium"
                      >
                        Board <ExternalLink size={13} />
                      </Link>
                      {OPEN.has(l.status) && (
                        <button
                          type="button"
                          disabled={busy === l.id}
                          onClick={() => cancel(l)}
                          className="text-alert ml-4 text-[13px] font-medium hover:underline disabled:opacity-50"
                        >
                          {busy === l.id ? "Cancelling…" : "Cancel"}
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={busy === `${l.id}:delete`}
                        onClick={() => remove(l)}
                        aria-label={`Delete market ${lotName(l)}`}
                        title="Delete this market (for test markets)"
                        className="text-ink-mute hover:text-alert ml-4 inline-flex items-center gap-1 align-middle text-[13px] font-medium disabled:opacity-50"
                      >
                        <Trash2 size={13} aria-hidden /> {busy === `${l.id}:delete` ? "Deleting…" : "Delete"}
                      </button>
                    </td>
                  </tr>
                  {open === l.id && (
                    <tr className="border-line border-b">
                      <td colSpan={7} className="bg-surface-2 px-5 pt-1 pb-4">
                        {!threads[l.id] ? (
                          <span className="text-ink-mute text-[13px]">Loading buyers…</span>
                        ) : threads[l.id].length === 0 ? (
                          <span className="text-ink-mute text-[13px]">No buyers were invited.</span>
                        ) : (
                          <ul className="flex flex-wrap gap-2">
                            {threads[l.id].map((t) => (
                              <li key={t.id}>
                                <Link
                                  href={`/admin/threads/${t.id}`}
                                  className="bg-surface border-line hover:border-line-strong inline-flex items-center gap-2 rounded-xl border px-3 py-2 text-[13px] transition-colors"
                                >
                                  <span className="font-semibold">{t.alias}</span>
                                  <span className="text-ink-mute">{t.status.replaceAll("_", " ")}</span>
                                  {t.best_offer_ngn ? <span className="num font-medium">{naira(t.best_offer_ngn)}</span> : null}
                                  {t.paused && <span className="text-alert font-semibold">paused</span>}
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
        </>
      )}
    </main>
  );
}

function MetricsStrip({ m }: { m: Metrics }) {
  const blocks = Object.values(m.guard_blocks ?? {}).reduce((a, b) => a + b, 0);
  const tiles: [string, string, string][] = [
    ["Deals closed", String(m.deals ?? 0), "markets that sold"],
    ["On the first offer", m.uplift_vs_first_offer_pct != null ? pct(m.uplift_vs_first_offer_pct) : "—", "average deal vs first bid"],
    ["Above the floor", m.uplift_vs_floor_pct != null ? pct(m.uplift_vs_floor_pct) : "—", "average deal vs farmer's floor"],
    ["Time to deal", m.median_minutes_to_deal != null ? duration(m.median_minutes_to_deal) : "—", "median, from start"],
    ["AI cost", `$${(m.llm_cost_usd ?? 0).toFixed(2)}`, `${blocks} guard block${blocks === 1 ? "" : "s"}`],
  ];
  return (
    <dl className="card bg-line mt-6 grid grid-cols-2 gap-px overflow-hidden sm:grid-cols-3 lg:grid-cols-5">
      {tiles.map(([k, v, note]) => (
        <div key={k} className="bg-surface px-5 py-4 last:col-span-2 sm:last:col-span-1">
          <dt className="text-ink-mute text-[12.5px] font-medium">{k}</dt>
          <dd className="num text-ink mt-1.5 text-[1.45rem] leading-none font-semibold tracking-[-0.02em]">{v}</dd>
          <dd className="text-ink-faint mt-1.5 text-[12px]">{note}</dd>
        </div>
      ))}
    </dl>
  );
}

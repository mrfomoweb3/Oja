/** Ọjà's mark: the letter Ọ (ring + dot below) on a lime tile. */
export function LogoMark({ size = 36, className = "" }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden className={`shrink-0 ${className}`}>
      <rect width="64" height="64" rx="16" fill="var(--color-lime)" />
      <circle cx="32" cy="27" r="14" fill="none" stroke="var(--color-leaf)" strokeWidth="7" />
      <circle cx="32" cy="51.5" r="4.5" fill="var(--color-leaf)" />
    </svg>
  );
}

export function Wordmark({ tone = "ink", size = 36, label }: { tone?: "ink" | "white"; size?: number; label?: string }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <LogoMark size={size} />
      <span className={`text-[22px] font-semibold tracking-[-0.02em] ${tone === "white" ? "text-white" : "text-ink"}`}>Ọjà</span>
      {label && <span className={`text-[13px] ${tone === "white" ? "text-white/80" : "text-ink-mute"}`}>{label}</span>}
    </span>
  );
}

/** A small status chip: a dot and a short fact ("Recorded run", "Live"). */
export function Chip({ children, tone = "plain", dot = true }: { children: React.ReactNode; tone?: "plain" | "lime" | "alert" | "glass"; dot?: boolean }) {
  const cls = {
    plain: "bg-surface border-line text-ink",
    lime: "bg-lime border-lime-2 text-lime-ink",
    alert: "bg-alert-soft border-alert/30 text-alert",
    glass: "glass text-white",
  }[tone];
  const dotCls = { plain: "bg-leaf", lime: "bg-leaf", alert: "bg-alert", glass: "bg-lime" }[tone];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[12px] font-medium ${cls}`}>
      {dot && <span aria-hidden className={`size-1.5 rounded-full ${dotCls}`} />}
      {children}
    </span>
  );
}

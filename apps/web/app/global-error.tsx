"use client";

/** Last resort when the root layout itself fails: plain HTML, no app styles needed. */
export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <html lang="en">
      <body style={{ fontFamily: "system-ui, sans-serif", background: "#f3f5ef", color: "#10261a", padding: "4rem 1.25rem" }}>
        <main style={{ maxWidth: "28rem", margin: "0 auto" }}>
          <h1 style={{ fontSize: "1.6rem" }}>Ọjà hit a problem</h1>
          <p style={{ color: "#4a5a50", lineHeight: 1.6 }}>Please try again in a few minutes.</p>
          <button onClick={reset} style={{ marginTop: "1rem", padding: "0.75rem 1.25rem", borderRadius: 999, border: 0, background: "#10261a", color: "#fff", fontSize: "1rem" }}>
            Try again
          </button>
        </main>
      </body>
    </html>
  );
}

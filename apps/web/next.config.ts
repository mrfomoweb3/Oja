import path from "node:path";
import type { NextConfig } from "next";

const API = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";
const apiOrigin = (() => {
  try {
    return new URL(API).origin;
  } catch {
    return "";
  }
})();
const isProd = process.env.NODE_ENV === "production";

/**
 * Content Security Policy. Scripts only from this site ('unsafe-inline' is needed for Next's
 * inline bootstrap without nonces; dev also needs 'unsafe-eval'). Network, audio and images
 * only from this site and the Ọjà API. No framing, no plugins, forms post only here.
 */
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isProd ? "" : " 'unsafe-eval'"}`,
  "style-src 'self' 'unsafe-inline'",
  `img-src 'self' data: blob: ${apiOrigin}`,
  "font-src 'self'",
  `connect-src 'self' ${apiOrigin}${isProd ? "" : " ws:"}`,
  `media-src 'self' blob: ${apiOrigin}`,
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
  ...(apiOrigin.startsWith("https:") ? ["upgrade-insecure-requests"] : []),
].join("; ");

const security = [
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()" },
  ...(isProd ? [{ key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains" }] : []),
];

/** Private pages: never indexed, never cached by shared caches, no referrer (share tokens live in URLs). */
const privatePage = [
  { key: "X-Robots-Tag", value: "noindex, nofollow" },
  { key: "Cache-Control", value: "private, no-store" },
  { key: "Referrer-Policy", value: "no-referrer" },
];

const nextConfig: NextConfig = {
  outputFileTracingRoot: path.join(__dirname),
  // the Docker image (Railway) runs Next's self-contained server; local dev and `next start` don't
  ...(process.env.NEXT_STANDALONE ? { output: "standalone" as const } : {}),
  poweredByHeader: false,
  async headers() {
    return [
      { source: "/:path*", headers: security },
      ...["/me", "/signin", "/admin", "/admin/:path*"].map((source) => ({ source, headers: privatePage })),
      // a real market's board carries its share token in ?t=; the recorded demo stays public
      { source: "/live/:id((?!demo$).*)", headers: privatePage },
    ];
  },
};

export default nextConfig;

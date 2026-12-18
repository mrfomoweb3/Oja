import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: ["/", "/join", "/live/demo"], disallow: ["/me", "/signin", "/admin", "/live/"] },
  };
}

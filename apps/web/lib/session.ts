/**
 * Server-side member session. The session token lives in an httpOnly cookie and only this
 * server talks to the API with it: page JavaScript never sees it.
 * Import from server components and server actions only.
 */
import { cookies } from "next/headers";

/** API_BASE (server-only, e.g. a private URL) wins over the public one the browser uses. */
export const SERVER_API = process.env.API_BASE ?? process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";
export const SESSION_COOKIE = "oja_session";

export async function sessionToken(): Promise<string | undefined> {
  return (await cookies()).get(SESSION_COOKIE)?.value;
}

export class ApiDown extends Error {}

/** Calls the API as the signed-in member. Network failure → ApiDown (the page shows a calm error). */
export async function memberFetch(path: string, init: RequestInit = {}, token?: string): Promise<Response> {
  const t = token ?? (await sessionToken());
  try {
    return await fetch(`${SERVER_API}${path}`, {
      ...init,
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        ...(t ? { Authorization: `Bearer ${t}` } : {}),
        ...(init.headers ?? {}),
      },
    });
  } catch {
    throw new ApiDown("api unreachable");
  }
}

"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { revalidatePath } from "next/cache";
import type { FormState } from "@/lib/account";
import { ApiDown, SESSION_COOKIE, memberFetch } from "@/lib/session";

const DOWN = "Ọjà's server isn't answering right now. Please try again in a minute.";

async function apiError(r: Response): Promise<string> {
  if (r.status === 401) return "You've been signed out. Send /web to the bot for a new sign-in link.";
  try {
    const body = await r.json();
    const d = body?.detail;
    if (typeof d === "string") return d.charAt(0).toUpperCase() + d.slice(1) + ".";
    if (Array.isArray(d) && d[0]?.msg) return String(d[0].msg).replace(/^Value error, /, "") + ".";
  } catch {}
  return `Something went wrong (${r.status}). Please try again.`;
}

/** Trade the one-time link token (from the bot) for a session cookie. */
export async function redeem(_: FormState, form: FormData): Promise<FormState> {
  const token = String(form.get("token") ?? "");
  let r: Response;
  try {
    r = await memberFetch("/api/auth/redeem", { method: "POST", body: JSON.stringify({ token }) }, "");
  } catch (e) {
    if (e instanceof ApiDown) return { error: DOWN };
    throw e;
  }
  if (r.status === 410 || r.status === 422) {
    return { error: "This sign-in link has expired or was already used. Send /web to the bot for a new one." };
  }
  if (!r.ok) return { error: await apiError(r) };
  const { session_token, expires_at } = (await r.json()) as { session_token: string; expires_at: string };
  (await cookies()).set(SESSION_COOKIE, session_token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    expires: new Date(expires_at),
  });
  redirect("/me");
}

const text = (form: FormData, k: string) => (form.has(k) ? String(form.get(k) ?? "").trim() : undefined);

export async function saveProfile(_: FormState, form: FormData): Promise<FormState> {
  const role = String(form.get("role") ?? "");
  const body: Record<string, unknown> = {
    display_name: text(form, "display_name") || null,
    preferred_language: text(form, "preferred_language"),
    location_text: text(form, "location_text"),
  };
  if (form.has("voice_editable")) body.prefers_voice = form.get("prefers_voice") === "on";
  if (role === "buyer") {
    const qty = text(form, "max_qty");
    body.buyer = {
      buyer_type: text(form, "buyer_type") || null,
      commodities: form.getAll("commodities").map(String),
      states_served: form.getAll("states_served").map(String),
      max_qty: qty ? Number(qty) : null,
      can_pickup: form.get("can_pickup") === "on",
    };
  }
  if (role === "vendor") {
    const years = text(form, "years_active");
    body.vendor = {
      categories: (text(form, "categories") ?? "").split(",").map((c) => c.trim()).filter(Boolean),
      account_name: text(form, "account_name") || null,
      social_handle: text(form, "social_handle") || null,
      years_active: years ? Number(years) : null,
    };
  }
  let r: Response;
  try {
    r = await memberFetch("/api/me", { method: "PATCH", body: JSON.stringify(body) });
  } catch (e) {
    if (e instanceof ApiDown) return { error: DOWN };
    throw e;
  }
  if (!r.ok) return { error: await apiError(r) };
  revalidatePath("/me");
  return { ok: "Saved. Ọjà uses these details from your next market." };
}

export async function signOut(): Promise<void> {
  try {
    await memberFetch("/api/auth/logout", { method: "POST" });
  } catch {} // signing out of this browser must work even if the API is down
  (await cookies()).delete(SESSION_COOKIE);
  redirect("/me?signed_out=1");
}

export async function deleteAccount(_: FormState, form: FormData): Promise<FormState> {
  if (String(form.get("confirm") ?? "").trim() !== "DELETE") {
    return { error: "Type DELETE in capitals to confirm." };
  }
  let r: Response;
  try {
    r = await memberFetch("/api/me/delete", { method: "POST", body: JSON.stringify({ confirm: "DELETE" }) });
  } catch (e) {
    if (e instanceof ApiDown) return { error: DOWN };
    throw e;
  }
  if (!r.ok) return { error: await apiError(r) };
  (await cookies()).delete(SESSION_COOKIE);
  redirect("/me?deleted=1");
}

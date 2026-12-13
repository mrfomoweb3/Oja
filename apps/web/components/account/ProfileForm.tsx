"use client";

import { useActionState, useState } from "react";
import { Check } from "lucide-react";
import { saveProfile } from "@/app/me/actions";
import type { FormState, Profile, ProfileOptions } from "@/lib/account";
import { BUYER_TYPE_LABEL } from "@/lib/account";

const input =
  "bg-surface border-line-strong text-ink placeholder:text-ink-faint focus:border-leaf focus:ring-leaf/20 w-full rounded-xl border px-3.5 py-2.5 text-[15px] outline-none focus:ring-4";

export function ProfileForm({ profile: p, options }: { profile: Profile; options: ProfileOptions }) {
  const [state, action, pending] = useActionState<FormState, FormData>(saveProfile, null);
  const [dirty, setDirty] = useState(false);

  return (
    <form action={action} onChange={() => setDirty(true)} className="mt-6 grid gap-5" onSubmit={() => setDirty(false)}>
      <input type="hidden" name="role" value={p.role} />

      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Name" hint="Other people only ever see your first name.">
          <input name="display_name" defaultValue={p.display_name ?? ""} maxLength={60} autoComplete="name" className={input} />
        </Field>
        <Field label="Language" hint="Ọjà writes and speaks to you in this language.">
          <select name="preferred_language" defaultValue={p.preferred_language} className={input}>
            {options.languages.map((l) => (
              <option key={l.id} value={l.id}>
                {l.label}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <Field
        label="Town or LGA"
        hint={
          p.shared_map_pin && !p.location_text
            ? "You shared a map pin in Telegram. Typing a town here replaces it."
            : p.state
              ? `Matched to ${p.state} State.`
              : "Used to find buyers and sellers near you."
        }
      >
        <input name="location_text" defaultValue={p.location_text ?? ""} required maxLength={80} placeholder="e.g. Zaria" className={input} />
      </Field>

      {p.role === "buyer" && <BuyerFields p={p} options={options} />}
      {p.role === "vendor" && <VendorFields p={p} />}

      <div className="border-line rounded-2xl border p-4">
        {p.voice_always ? (
          <p className="text-ink-mute text-[14px] leading-snug">
            <span className="text-ink font-medium">Voice notes are always on.</span> Farmers get every update as a voice note as well as text.
          </p>
        ) : (
          <label className="flex cursor-pointer items-start gap-3">
            <input type="hidden" name="voice_editable" value="1" />
            <input type="checkbox" name="prefers_voice" defaultChecked={p.prefers_voice} className="accent-leaf mt-1 size-4" />
            <span className="text-[14px] leading-snug">
              <span className="text-ink font-medium">Send me voice notes too</span>
              <span className="text-ink-mute block">Off means text only. If you send a voice note, Ọjà answers with one either way.</span>
            </span>
          </label>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-4 pt-1">
        <button
          type="submit"
          disabled={pending}
          className="bg-ink rounded-full px-6 py-3 text-[15px] font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-60"
        >
          {pending ? "Saving…" : "Save changes"}
        </button>
        <p aria-live="polite" className="text-[14px]">
          {state?.error ? (
            <span role="alert" className="text-alert">
              {state.error}
            </span>
          ) : state?.ok && !dirty ? (
            <span className="text-leaf inline-flex items-center gap-1.5 font-medium">
              <Check size={16} /> {state.ok}
            </span>
          ) : null}
        </p>
      </div>
    </form>
  );
}

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="grid content-start gap-1.5">
      <span className="text-ink text-[14px] font-medium">{label}</span>
      {children}
      {hint && <span className="text-ink-faint text-[13px] leading-snug">{hint}</span>}
    </label>
  );
}

function ChipGroup({ legend, hint, name, items, selected }: {
  legend: string;
  hint?: string;
  name: string;
  items: { id: string; label: string }[];
  selected: string[];
}) {
  const set = new Set(selected);
  return (
    <fieldset>
      <legend className="text-ink text-[14px] font-medium">{legend}</legend>
      {hint && <p className="text-ink-faint mt-0.5 text-[13px]">{hint}</p>}
      <div className="mt-2.5 flex flex-wrap gap-2">
        {items.map((it) => (
          <label key={it.id} className="cursor-pointer">
            <input type="checkbox" name={name} value={it.id} defaultChecked={set.has(it.id)} className="peer sr-only" />
            <span className="border-line-strong text-ink-mute peer-checked:border-lime-2 peer-checked:bg-lime peer-checked:text-lime-ink peer-focus-visible:ring-leaf/30 inline-flex rounded-full border px-3 py-1.5 text-[13.5px] capitalize transition-colors peer-focus-visible:ring-4">
              {it.label}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function BuyerFields({ p, options }: { p: Profile; options: ProfileOptions }) {
  const b = p.buyer ?? { buyer_type: null, commodities: [], states_served: [], max_qty: null, can_pickup: true };
  return (
    <div className="border-line grid gap-5 border-t pt-5">
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="What kind of buyer are you?">
          <select name="buyer_type" defaultValue={b.buyer_type ?? ""} className={input}>
            <option value="">Not set</option>
            {options.buyer_types.map((t) => (
              <option key={t} value={t}>
                {BUYER_TYPE_LABEL[t] ?? t}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Most you buy at once" hint="In bags or the crop's usual unit. Leave empty for no limit.">
          <input name="max_qty" type="number" min={0} step="any" inputMode="decimal" defaultValue={b.max_qty ?? ""} className={input} />
        </Field>
      </div>
      <ChipGroup legend="Crops you buy" hint="Ọjà only invites you to markets for these." name="commodities" items={options.commodities} selected={b.commodities} />
      <ChipGroup
        legend="States you buy in"
        name="states_served"
        items={options.states.map((s) => ({ id: s, label: s }))}
        selected={b.states_served}
      />
      <label className="flex cursor-pointer items-center gap-3 text-[14px]">
        <input type="checkbox" name="can_pickup" defaultChecked={b.can_pickup} className="accent-leaf size-4" />
        <span className="text-ink font-medium">I can collect from the farm</span>
      </label>
    </div>
  );
}

function VendorFields({ p }: { p: Profile }) {
  const v = p.vendor ?? { categories: [], account_name: null, social_handle: null, years_active: null };
  return (
    <div className="border-line grid gap-5 border-t pt-5">
      <Field label="What you sell" hint="Separate with commas, e.g. phones, laptops, accessories.">
        <input name="categories" defaultValue={v.categories.join(", ")} required className={input} />
      </Field>
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Instagram or WhatsApp handle">
          <input name="social_handle" defaultValue={v.social_handle ?? ""} maxLength={80} className={input} />
        </Field>
        <Field label="Years selling">
          <input name="years_active" type="number" min={0} max={100} step="any" inputMode="decimal" defaultValue={v.years_active ?? ""} className={input} />
        </Field>
      </div>
      <Field
        label="Name on your bank account"
        hint="Shoppers see a warning when this doesn't match your business name. Ọjà never asks for or stores account numbers."
      >
        <input name="account_name" defaultValue={v.account_name ?? ""} maxLength={80} className={input} />
      </Field>
    </div>
  );
}

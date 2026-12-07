"use server";

import { revalidatePath } from "next/cache";
import { assertRole } from "@/lib/auth";
import { dbMessage } from "@/lib/admin-action";
import { fromZodError, type ActionState } from "@/lib/action-state";
import { createClient } from "@/lib/supabase/server";
import { aiReviewSchema, classTimingSchema, demoPolicySchema, policySchema } from "@/lib/validation";

/** Saves the default policy. Running sessions keep the snapshot copied at their start. */
export async function savePolicy(_prev: ActionState, form: FormData): Promise<ActionState> {
  try {
    await assertRole("admin");
  } catch {
    return { ok: false, message: "You are not allowed to do that." };
  }
  const raw: Record<string, unknown> = {};
  for (const [k, v] of form.entries()) {
    if (typeof v !== "string") continue;
    if (k === "left_early_counts_as") raw[k] = v;
    else if (k === "warn_high" || k === "warn_low") continue;
    else raw[k] = v === "" ? undefined : Number(v);
  }
  raw.warn_attendance_pct = [Number(form.get("warn_high")), Number(form.get("warn_low"))];
  const parsed = policySchema.safeParse(raw);
  if (!parsed.success) return fromZodError(parsed.error);
  const supabase = await createClient();
  const { data: current, error: readError } = await supabase.from("settings").select("value").eq("key", "policy").maybeSingle();
  const readMessage = dbMessage(readError);
  if (readMessage) return { ok: false, message: readMessage };
  const saved = current?.value && typeof current.value === "object" && !Array.isArray(current.value) ? current.value : {};
  const timingKeys = [
    "present_until_pct", "late_until_pct", "door_marks_until_pct", "first_mismatch_check_pct",
    "mismatch_interval_pct", "verify_window_pct", "recheck_before_end_pct", "recheck_window_pct",
  ] as const;
  const value = { ...parsed.data, ...Object.fromEntries(timingKeys.flatMap((key) => key in saved ? [[key, saved[key]]] : [])) };
  const { error } = await supabase.from("settings").upsert({ key: "policy", value, updated_at: new Date().toISOString() });
  const msg = dbMessage(error);
  if (msg) return { ok: false, message: msg };
  revalidatePath("/admin/settings");
  return { ok: true, message: "Policy saved. It applies to sessions that start from now on." };
}

/** Updates only the class-time percentages while preserving the rest of the attendance policy. */
export async function saveClassTiming(_prev: ActionState, form: FormData): Promise<ActionState> {
  try {
    await assertRole("admin");
  } catch {
    return { ok: false, message: "You are not allowed to do that." };
  }
  const raw = Object.fromEntries(Array.from(form.entries(), ([key, value]) => [key, typeof value === "string" ? Number(value) : value]));
  const parsed = classTimingSchema.safeParse(raw);
  if (!parsed.success) return fromZodError(parsed.error);
  const supabase = await createClient();
  const { data, error: readError } = await supabase.from("settings").select("value").eq("key", "policy").maybeSingle();
  const readMessage = dbMessage(readError);
  if (readMessage) return { ok: false, message: readMessage };
  const base = data?.value && typeof data.value === "object" && !Array.isArray(data.value) ? data.value : {};
  const { error } = await supabase.from("settings").upsert({
    key: "policy",
    value: { ...base, ...parsed.data },
    updated_at: new Date().toISOString(),
  });
  const message = dbMessage(error);
  if (message) return { ok: false, message };
  revalidatePath("/admin/settings");
  revalidatePath("/admin/settings/class-timing");
  revalidatePath("/admin/demo");
  return { ok: true, message: "Class timing percentages saved. They apply to sessions started from now on." };
}

/** Saves separate rules applied when starting short (5/10/15-minute) demo classes. */
export async function saveDemoPolicy(_prev: ActionState, form: FormData): Promise<ActionState> {
  try {
    await assertRole("admin");
  } catch {
    return { ok: false, message: "You are not allowed to do that." };
  }
  const raw: Record<string, unknown> = {};
  for (const [key, value] of form.entries()) {
    if (typeof value !== "string" || key.startsWith("$") || value === "") continue;
    raw[key] = Number(value);
  }
  const parsed = demoPolicySchema.safeParse(raw);
  if (!parsed.success) return fromZodError(parsed.error);
  const supabase = await createClient();
  const { error } = await supabase.from("settings").upsert({
    key: "demo_policy",
    value: parsed.data,
    updated_at: new Date().toISOString(),
  });
  const msg = dbMessage(error);
  if (msg) return { ok: false, message: msg };
  revalidatePath("/admin/settings");
  revalidatePath("/admin/demo");
  return { ok: true, message: "Demo class rules saved. They apply to short demo classes started from now on." };
}

/** AI findings are recommendations by default; automatic corrections require an explicit admin setting. */
export async function saveAiReview(_prev: ActionState, form: FormData): Promise<ActionState> {
  try {
    await assertRole("admin");
  } catch {
    return { ok: false, message: "You are not allowed to do that." };
  }
  const engine = String(form.get("engine") ?? "");
  const [provider, ...rest] = engine === "custom" ? ["opencode", String(form.get("custom_model") ?? "").trim()] : engine.split("|");
  const parsed = aiReviewSchema.safeParse({
    mode: form.get("mode"),
    provider,
    model: rest.join("|"),
    live_checks: form.get("live_checks") === "on",
    auto_apply_min_confidence: Number(form.get("auto_apply_min_confidence")),
  });
  if (!parsed.success) return fromZodError(parsed.error);
  const supabase = await createClient();
  const { error } = await supabase.from("settings").upsert({
    key: "ai_review", value: parsed.data, updated_at: new Date().toISOString(),
  });
  const msg = dbMessage(error);
  if (msg) return { ok: false, message: msg };
  revalidatePath("/admin/settings");
  revalidatePath("/admin/ai-review");
  return { ok: true, message: "AI review settings saved." };
}

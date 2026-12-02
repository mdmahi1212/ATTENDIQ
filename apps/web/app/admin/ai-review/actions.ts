"use server";

import { revalidatePath } from "next/cache";
import { assertRole } from "@/lib/auth";
import type { ActionState } from "@/lib/action-state";
import { createClient } from "@/lib/supabase/server";

export async function resolveAiFinding(_prev: ActionState, form: FormData): Promise<ActionState> {
  let actorId: string;
  try {
    actorId = (await assertRole("admin")).id;
  } catch {
    return { ok: false, message: "You are not allowed to do that." };
  }
  const id = form.get("finding_id");
  const decision = form.get("decision");
  if (typeof id !== "string" || !/^[0-9a-f-]{36}$/i.test(id) || !["apply", "reject"].includes(String(decision))) {
    return { ok: false, message: "Invalid AI review decision." };
  }
  const supabase = await createClient();
  if (decision === "apply") {
    const { data, error } = await supabase.rpc("apply_ai_review_finding", { p_finding: id });
    if (error) return { ok: false, message: error.message };
    if (data !== "applied") return { ok: false, message: "This finding is stale or not eligible to apply." };
  } else {
    const { error } = await supabase.from("ai_review_findings").update({
      resolution: "rejected", resolved_at: new Date().toISOString(), resolved_by: actorId,
    }).eq("id", id).eq("resolution", "pending");
    if (error) return { ok: false, message: error.message };
  }
  revalidatePath("/admin/ai-review");
  revalidatePath("/admin/reports");
  return { ok: true, message: decision === "apply" ? "AI correction applied and audited." : "Finding dismissed." };
}

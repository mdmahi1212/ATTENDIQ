import { z } from "zod";
import { json, requireDevice } from "@/lib/edge/route-helpers";
import { createAdminClient } from "@/lib/supabase/admin";

export const runtime = "nodejs";
const paramsSchema = z.object({ jobId: z.string().uuid() });
const resultSchema = z.object({
  findings: z.array(z.object({
    student_id: z.string().uuid(), current_status: z.enum(["pending", "present", "late", "absent", "left_early", "excused"]),
    proposed_status: z.enum(["present", "late", "absent"]), confidence: z.number().min(0).max(1),
    reason: z.string().min(1).max(800), evidence_event_ids: z.array(z.string().uuid()).max(100),
  })).max(300),
});

/** Store constrained findings and optionally apply only high-confidence, still-current cases. */
export async function POST(request: Request, context: RouteContext<"/api/edge/v1/ai-review/jobs/[jobId]/result">) {
  const device = await requireDevice(request, ["edge"]);
  if (device instanceof Response) return device;
  const params = paramsSchema.safeParse(await context.params);
  const body = resultSchema.safeParse(await request.json().catch(() => null));
  if (!params.success || !body.success) return json({ error: "invalid review result" }, 400);
  const admin = createAdminClient();
  const { data: job, error: jobError } = await admin.from("ai_review_jobs").select("id,session_id,model,status,claimed_by,input_event_ids").eq("id", params.data.jobId).maybeSingle();
  if (jobError || !job || job.status !== "claimed" || job.claimed_by !== device.id) return json({ error: "job is not claimed by this device" }, 409);
  const [{ data: attendance }, { data: setting }] = await Promise.all([
    admin.from("attendance").select("student_id,status,method").eq("session_id", job.session_id),
    admin.from("settings").select("value").eq("key", "ai_review").maybeSingle(),
  ]);
  const roster = new Map((attendance ?? []).map((row) => [row.student_id, row]));
  const validEvents = new Set(job.input_event_ids);
  const citedIds = [...new Set(body.data.findings.flatMap((finding) => finding.evidence_event_ids))].filter((id) => validEvents.has(id));
  const [{ data: edgeEvidence }, { data: verifyEvidence }] = await Promise.all([
    citedIds.length ? admin.from("edge_events").select("event_id,payload").eq("session_id", job.session_id).in("event_id", citedIds) : Promise.resolve({ data: [] }),
    citedIds.length ? admin.from("verification_attempts").select("id,student_id,request_id").in("id", citedIds) : Promise.resolve({ data: [] }),
  ]);
  const requestIds = [...new Set((verifyEvidence ?? []).map((attempt) => attempt.request_id))];
  const { data: verifyRequests } = requestIds.length
    ? await admin.from("verification_requests").select("id,session_id").eq("session_id", job.session_id).in("id", requestIds)
    : { data: [] };
  const eventStudent = new Map<string, string>();
  for (const event of edgeEvidence ?? []) {
    const payload = event.payload && typeof event.payload === "object" && !Array.isArray(event.payload) ? event.payload : {};
    if (typeof payload.student_id === "string") eventStudent.set(event.event_id, payload.student_id);
  }
  const validRequests = new Set((verifyRequests ?? []).map((row) => row.id));
  for (const attempt of verifyEvidence ?? []) if (validRequests.has(attempt.request_id)) eventStudent.set(attempt.id, attempt.student_id);
  const config = setting?.value && typeof setting.value === "object" && !Array.isArray(setting.value) ? setting.value : {};
  if (config.mode === "off") {
    await admin.from("ai_review_jobs").update({ status: "complete", completed_at: new Date().toISOString(), updated_at: new Date().toISOString() })
      .eq("id", job.id).eq("claimed_by", device.id);
    return json({ stored: 0, applied: 0, cancelled: true });
  }
  const autoMode = config.mode === "auto_apply";
  const minConfidence = typeof config.auto_apply_min_confidence === "number" ? config.auto_apply_min_confidence : 0.98;
  let stored = 0;
  let applied = 0;
  for (const finding of body.data.findings) {
    const current = roster.get(finding.student_id);
    if (!current || current.status !== finding.current_status || finding.proposed_status === finding.current_status ||
        !finding.evidence_event_ids.length || finding.evidence_event_ids.some((id) => !validEvents.has(id)) ||
        !finding.evidence_event_ids.some((id) => eventStudent.get(id) === finding.student_id)) continue;
    const { data, error } = await admin.from("ai_review_findings").insert({
      job_id: job.id, session_id: job.session_id, student_id: finding.student_id, current_status: finding.current_status,
      proposed_status: finding.proposed_status, confidence: finding.confidence, reason: finding.reason,
      evidence_event_ids: finding.evidence_event_ids, model: job.model, prompt_version: "attendance-review-v1",
    }).select("id").single();
    if (error || !data) continue;
    stored += 1;
    if (autoMode && finding.confidence >= minConfidence && !["manual", "appeal"].includes(current.method ?? "") &&
        !["excused", "left_early"].includes(current.status)) {
      const { data: appliedResult } = await admin.rpc("apply_ai_review_finding", { p_finding: data.id, p_auto: true });
      if (appliedResult === "applied") applied += 1;
    }
  }
  const { error: updateError } = await admin.from("ai_review_jobs").update({ status: "complete", completed_at: new Date().toISOString(), updated_at: new Date().toISOString() })
    .eq("id", job.id).eq("claimed_by", device.id);
  if (updateError) return json({ error: "could not complete review job" }, 500);
  return json({ stored, applied });
}

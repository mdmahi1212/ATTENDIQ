import { z } from "zod";
import { json, requireDevice } from "@/lib/edge/route-helpers";
import { createAdminClient } from "@/lib/supabase/admin";

export const runtime = "nodejs";
const paramsSchema = z.object({ jobId: z.string().uuid() });
const bodySchema = z.object({ reason: z.string().max(300).optional() });

export async function POST(request: Request, context: RouteContext<"/api/edge/v1/ai-review/jobs/[jobId]/defer">) {
  const device = await requireDevice(request, ["edge"]);
  if (device instanceof Response) return device;
  const params = paramsSchema.safeParse(await context.params);
  const body = bodySchema.safeParse(await request.json().catch(() => ({})));
  if (!params.success || !body.success) return json({ error: "invalid job id or body" }, 400);
  const admin = createAdminClient();
  const { error } = await admin.from("ai_review_jobs").update({ status: "pending", claimed_by: null, claimed_at: null, error: body.data.reason ?? null, updated_at: new Date().toISOString() })
    .eq("id", params.data.jobId).eq("claimed_by", device.id).eq("status", "claimed");
  if (error) return json({ error: "could not defer review job" }, 500);
  return json({ deferred: true });
}

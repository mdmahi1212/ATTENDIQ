import type { NextRequest } from "next/server";
import { json, requireDevice } from "@/lib/edge/route-helpers";
import { createAdminClient } from "@/lib/supabase/admin";

export const runtime = "nodejs";

/** Claim one local model review job for the room bound to this edge key. */
export async function GET(request: NextRequest) {
  const device = await requireDevice(request, ["edge"]);
  if (device instanceof Response) return device;
  const { data, error } = await createAdminClient().rpc("claim_ai_review_job", { p_device: device.id });
  if (error) return json({ error: "could not claim review job" }, 500);
  return data ? json(data) : new Response(null, { status: 204, headers: { "Cache-Control": "no-store" } });
}

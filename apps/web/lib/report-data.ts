import "server-only";
import { z } from "zod";
import { summarize, type ReportInput } from "@/lib/report";
import { fetchAllRows } from "@/lib/supabase/paged";
import { createClient } from "@/lib/supabase/server";
import { policySchema } from "@/lib/validation";

export const reportFilterSchema = z.object({
  section: z.guid(),
  from: z.iso.date().optional(),
  to: z.iso.date().optional(),
  sim: z.enum(["1"]).optional(),
});
export type ReportFilter = z.infer<typeof reportFilterSchema>;

type ReportAttendanceRow = {
  student_id: string;
  status: ReportInput["status"];
  profiles: { full_name: string | null; student_no: string | null; is_simulated: boolean } | null;
};

/** Per-student summary for one section over held (ended/locked) sessions, RLS-scoped to the caller. */
export async function loadReport(f: ReportFilter) {
  const supabase = await createClient();

  // One row per student per held session. Paged: a whole term can pass the 1,000-row cap, and a
  // truncated read silently flattens every percentage.
  const rows = await fetchAllRows<ReportAttendanceRow>((from, to) => {
    let q = supabase
      .from("attendance")
      .select(
        "student_id, status, class_sessions!inner(section_id, session_date, state), profiles!attendance_student_id_fkey(full_name, student_no, is_simulated)",
      )
      .eq("class_sessions.section_id", f.section)
      .in("class_sessions.state", ["ended", "locked"])
      .order("student_id")
      .order("session_id")
      .range(from, to);
    if (f.from) q = q.gte("class_sessions.session_date", f.from);
    if (f.to) q = q.lte("class_sessions.session_date", f.to);
    return q;
  });

  // The class counter must follow the same filters as the rows, or the denominator describes a
  // different period than the numerator.
  let sessionsQuery = supabase
    .from("class_sessions")
    .select("*", { count: "exact", head: true })
    .eq("section_id", f.section)
    .in("state", ["ended", "locked"]);
  if (f.from) sessionsQuery = sessionsQuery.gte("session_date", f.from);
  if (f.to) sessionsQuery = sessionsQuery.lte("session_date", f.to);
  if (f.sim !== "1") sessionsQuery = sessionsQuery.eq("is_simulation", false);

  const [{ count: sessions }, { data: pol }] = await Promise.all([
    sessionsQuery,
    supabase.from("settings").select("value").eq("key", "policy").maybeSingle(),
  ]);

  const policy = policySchema.safeParse(pol?.value);
  const input: ReportInput[] = rows
    .filter((r) => f.sim === "1" || !r.profiles?.is_simulated)
    .map((r) => ({
      student_id: r.student_id,
      status: r.status,
      full_name: r.profiles?.full_name ?? "?",
      student_no: r.profiles?.student_no ?? null,
      is_simulated: r.profiles?.is_simulated ?? false,
    }));
  const summary = summarize(input, {
    lateWeight: policy.success ? policy.data.late_weight : 1,
    leftEarly: policy.success ? policy.data.left_early_counts_as : "absent",
  });
  const warn = policy.success ? policy.data.warn_attendance_pct : ([85, 75] as [number, number]);
  return { summary, sessions: sessions ?? 0, warn };
}

import { ArrowLeft, DoorOpen, LogIn, LogOut, ScanFace, TriangleAlert, UserX } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { PageHeader } from "@/components/app-shell";
import { Panel } from "@/components/dash";
import { StateBadge } from "@/components/state-badge";
import { FinalCheckPanel } from "@/app/sessions/[id]/final-check-panel";
import { DEMO_KIND_LABEL, demoKind, demoTally } from "@/lib/demo";
import { eventLog, FLAG_TEXT, presenceTimeline, type LogLine, type RawEvent } from "@/lib/demo-report";
import { parseFinalCheck } from "@/lib/final-check";
import { ATT_STATUS_LABEL, type AttStatus } from "@/lib/status";
import { createAdminClient } from "@/lib/supabase/admin";
import { createClient } from "@/lib/supabase/server";
import { fmtSeoul } from "@/lib/time";

export const metadata = { title: "Demo class report" };

const ICON = { in: LogIn, out: LogOut, room: ScanFace, alert: TriangleAlert, unknown: UserX, info: DoorOpen } as const;
const TONE = { present: "text-emerald-600", late: "text-amber-600", absent: "text-red-600" } as Record<string, string>;
// Professor alerts worth showing in the log (staff notifications of this class).
const ALERT_TYPES = ["count_alert", "unknown_in_room", "left_no_return", "final_check"];
// Messages to students that explain what happened (who was asked to verify).
const ASK_TYPES: Record<string, string> = { verify_now: "Asked to verify on their phone", recheck_now: "Asked to confirm they are still in class" };

/** Every event of the class, read 1000 rows at a time (the API's row cap; the room camera reports every 5 s). */
async function allEvents(admin: ReturnType<typeof createAdminClient>, id: string): Promise<{ data: RawEvent[] }> {
  const rows: RawEvent[] = [];
  for (let from = 0; from < 50_000; from += 1000) {
    const { data } = await admin
      .from("edge_events")
      .select("event_type, observed_at, payload")
      .eq("session_id", id)
      .not("event_type", "in", "(EDGE_HEARTBEAT,OCCUPANCY_UPDATED)")
      .order("observed_at")
      .range(from, from + 999);
    rows.push(...((data ?? []) as RawEvent[]));
    if (!data || data.length < 1000) break;
  }
  return { data: rows };
}

/** Everything about one finished demo class: result, final room check, every student, and the event log. */
export default async function DemoReport({ params }: PageProps<"/admin/demo/[id]">) {
  const { id } = await params;
  const supabase = await createClient();
  const { data: s } = await supabase
    .from("class_sessions")
    .select("id, state, starts_at, ends_at, is_makeup, policy, final_check, final_check_at, final_check_requested_at, sections(section_no, courses(code, title)), rooms(code)")
    .eq("id", id)
    .maybeSingle();
  if (!s) notFound();
  const admin = createAdminClient(); // admin-only page (admin layout): device events + staff alerts
  const [{ data: att }, { data: events }, { data: alerts }] = await Promise.all([
    supabase
      .from("attendance")
      .select("student_id, status, method, flags, note, first_seen_at, profiles!attendance_student_id_fkey(full_name, student_no)")
      .eq("session_id", id),
    allEvents(admin, id),
    admin
      .from("notifications")
      .select("type, title, body, created_at, user_id")
      .eq("data->>session_id", id)
      .in("type", [...ALERT_TYPES, ...Object.keys(ASK_TYPES)])
      .order("created_at")
      .limit(200),
  ]);

  const names = new Map((att ?? []).map((a) => [a.student_id, a.profiles?.full_name ?? "?"]));
  const name = (sid: string) => names.get(sid) ?? "a student not in this class";
  const alertLines: LogLine[] = [];
  const seen = new Set<string>(); // the same alert goes to every staff member: show it once
  for (const n of alerts ?? []) {
    if (ASK_TYPES[n.type]) {
      alertLines.push({ at: n.created_at, kind: "info", text: `${ASK_TYPES[n.type]}: ${name(n.user_id)}` });
      continue;
    }
    const key = `${n.type}|${n.created_at.slice(0, 16)}`;
    if (seen.has(key)) continue;
    seen.add(key);
    alertLines.push({ at: n.created_at, kind: "alert", text: `Professor alert: ${n.title}${n.body ? ` - ${n.body}` : ""}` });
  }
  const log = eventLog(events, name, alertLines);
  const stays = presenceTimeline(events);
  const t = demoTally(att ?? []);
  const fc = parseFinalCheck(s.final_check);
  const minutes = Math.round((Date.parse(s.ends_at) - Date.parse(s.starts_at)) / 60000);
  const students = [...(att ?? [])].sort((a, b) => (a.profiles?.full_name ?? "").localeCompare(b.profiles?.full_name ?? ""));

  return (
    <>
      <Link href="/admin/demo" className="mb-2 inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
        <ArrowLeft className="size-4" /> Demo
      </Link>
      <PageHeader
        title={`${s.sections?.courses?.code}-${s.sections?.section_no} · demo class report`}
        description={`${fmtSeoul(s.starts_at, "yyyy-MM-dd HH:mm")}–${fmtSeoul(s.ends_at, "HH:mm")} (Seoul) · ${minutes} min · room ${s.rooms?.code ?? "—"} · ${s.is_makeup ? DEMO_KIND_LABEL[demoKind(s.policy)] : "Timetable class"}`}
        actions={
          <span className="inline-flex items-center gap-2">
            <StateBadge state={s.state} />
            <Link href={`/sessions/${id}/dashboard`} className="rounded-lg bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground">Charts (dashboard)</Link>
            <Link href={`/sessions/${id}`} className="rounded-lg border px-3 py-1.5 text-xs font-medium hover:bg-muted">Class page</Link>
          </span>
        }
      />

      <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-5" data-testid="demo-report-totals">
        {[
          ["Present", t.present, TONE.present],
          ["Late", t.late, TONE.late],
          ["Absent", t.absent, TONE.absent],
          ["Left, not back", t.left, ""],
          ["In room at end", fc?.people_in_room ?? "—", ""],
        ].map(([label, v, tone]) => (
          <div key={label as string} className="rounded-2xl border bg-card p-3">
            <div className={`text-2xl font-semibold tabular-nums ${tone}`}>{v}</div>
            <div className="text-xs text-muted-foreground">{label}</div>
          </div>
        ))}
      </div>

      <FinalCheckPanel ended check={fc} at={s.final_check_at} requestedAt={s.final_check_requested_at} />

      <div className="grid gap-4 lg:grid-cols-[1fr_1.1fr]">
        <Panel title={`Students (${students.length})`}>
          <ul className="divide-y text-sm" data-testid="demo-report-students">
            {students.map((a) => {
              const flags = (a.flags ?? []).filter((f) => FLAG_TEXT[f]);
              return (
                <li key={a.student_id} className="py-2">
                  <div className="flex items-center gap-2">
                    <span className="font-medium">{a.profiles?.full_name}</span>
                    <span className={`ml-auto font-medium ${TONE[a.status] ?? ""}`}>{ATT_STATUS_LABEL[a.status as AttStatus] ?? a.status}</span>
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {a.method ? `by ${a.method === "gate" ? "door camera" : a.method === "room" ? "room camera" : a.method}` : "never seen"}
                    {a.first_seen_at ? ` at ${fmtSeoul(a.first_seen_at, "HH:mm:ss")}` : ""}
                    {flags.length ? ` · ${flags.map((f) => FLAG_TEXT[f]).join(", ")}` : ""}
                  </div>
                  {a.note && <div className="text-xs">{a.note}</div>}
                  {stays.get(a.student_id)?.length ? (
                    <div className="text-xs text-muted-foreground" data-testid="presence-timeline">
                      in the room{" "}
                      {stays.get(a.student_id)!.map((st) => `${fmtSeoul(st.from, "HH:mm:ss")}–${fmtSeoul(st.to, "HH:mm:ss")}`).join(", then ")}
                    </div>
                  ) : null}
                </li>
              );
            })}
          </ul>
        </Panel>

        <Panel title={`What happened (${log.length})`}>
          {!log.length ? (
            <p className="text-sm text-muted-foreground">No camera events were recorded for this class.</p>
          ) : (
            <ol className="max-h-[32rem] space-y-1.5 overflow-y-auto pr-1 text-sm" data-testid="demo-report-log">
              {log.map((l, i) => {
                const Icon = ICON[l.kind];
                return (
                  <li key={i} className="flex gap-2">
                    <span className="w-16 shrink-0 tabular-nums text-muted-foreground">{fmtSeoul(l.at, "HH:mm:ss")}</span>
                    <Icon className={`mt-0.5 size-4 shrink-0 ${l.kind === "alert" || l.kind === "unknown" ? "text-amber-600" : l.kind === "out" ? "text-red-600" : "text-primary"}`} />
                    <span>{l.text}</span>
                  </li>
                );
              })}
            </ol>
          )}
        </Panel>
      </div>
    </>
  );
}

import Link from "next/link";
import { Empty, Panel } from "@/components/dash";
import { createClient } from "@/lib/supabase/server";
import { DEMO_KIND_LABEL, demoKind, demoTally as tally } from "@/lib/demo";
import { fmtSeoul } from "@/lib/time";

const SHOW = 30;

/** Finished demo classes (short classes started from this page), newest first, each linking to its full record. */
export async function DemoHistory() {
  const supabase = await createClient();
  const { data } = await supabase
    .from("class_sessions")
    .select("id, state, starts_at, ends_at, final_check, policy, sections(section_no, courses(code)), attendance(status, flags)")
    .eq("is_makeup", true)
    .eq("is_simulation", false)
    .in("state", ["ended", "locked"])
    .order("starts_at", { ascending: false })
    .limit(SHOW);

  return (
    <Panel title="Demo history" className="mt-4">
      {!data?.length ? (
        <Empty>No finished demo classes yet.</Empty>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-muted-foreground">
              <tr>
                <th className="py-1 pr-3 font-medium">When</th>
                <th className="px-2 py-1 font-medium">Class</th>
                <th className="px-2 py-1 font-medium">Type</th>
                <th className="px-2 py-1 font-medium">Length</th>
                <th className="px-2 py-1 font-medium">Present</th>
                <th className="px-2 py-1 font-medium">Late</th>
                <th className="px-2 py-1 font-medium">Absent</th>
                <th className="px-2 py-1 font-medium">Left, not back</th>
                <th className="px-2 py-1 font-medium">In room at end</th>
                <th className="px-2 py-1" />
              </tr>
            </thead>
            <tbody className="divide-y tabular-nums">
              {data.map((s) => {
                const t = tally(s.attendance ?? []);
                const minutes = Math.round((Date.parse(s.ends_at) - Date.parse(s.starts_at)) / 60000);
                const fc = s.final_check as { people_in_room?: number } | null;
                return (
                  <tr key={s.id}>
                    <td className="whitespace-nowrap py-2 pr-3">{fmtSeoul(s.starts_at, "MMM d, HH:mm")}</td>
                    <td className="px-2">{s.sections?.courses?.code}-{s.sections?.section_no}</td>
                    <td className="whitespace-nowrap px-2">{DEMO_KIND_LABEL[demoKind(s.policy)]}</td>
                    <td className="px-2">{minutes} min</td>
                    <td className="px-2 text-emerald-600 dark:text-emerald-400">{t.present}</td>
                    <td className="px-2 text-amber-600 dark:text-amber-400">{t.late}</td>
                    <td className="px-2 text-red-600 dark:text-red-400">{t.absent}</td>
                    <td className="px-2">{t.left}</td>
                    <td className="px-2">{fc?.people_in_room ?? "—"}</td>
                    <td className="whitespace-nowrap px-2 text-right">
                      <Link href={`/admin/demo/${s.id}`} className="rounded-lg bg-primary px-2.5 py-1 text-xs font-medium text-primary-foreground">Report</Link>{" "}
                      <Link href={`/sessions/${s.id}/dashboard`} className="rounded-lg border px-2.5 py-1 text-xs font-medium hover:bg-muted">Dashboard</Link>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-muted-foreground">Last {SHOW} finished demo classes. Press Report to see every student, who left, the final room check and everything that happened, in order.</p>
        </div>
      )}
    </Panel>
  );
}

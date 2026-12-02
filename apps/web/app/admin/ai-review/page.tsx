import { PageHeader } from "@/components/app-shell";
import { createClient } from "@/lib/supabase/server";
import { FindingActions } from "./finding-actions";

export default async function AiReviewPage() {
  const supabase = await createClient();
  const [{ data: jobs }, { data: findings }] = await Promise.all([
    supabase.from("ai_review_jobs").select("id,session_id,stage,status,model,mode,created_at,completed_at,error").order("created_at", { ascending: false }).limit(30),
    supabase.from("ai_review_findings").select("id,session_id,student_id,current_status,proposed_status,confidence,reason,evidence_event_ids,resolution,model,created_at").order("created_at", { ascending: false }).limit(100),
  ]);
  return (
    <>
      <PageHeader title="AI attendance review" description="Class event timelines reviewed by the local model. Every proposed or applied correction links to its source event IDs." />
      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Recent review jobs</h2>
        <div className="overflow-x-auto rounded-lg border"><table className="w-full text-sm"><thead><tr className="border-b text-left"><th className="p-3">Session</th><th>Stage</th><th>Status</th><th>Model</th><th>Started</th></tr></thead><tbody>
          {(jobs ?? []).map((job) => <tr key={job.id} className="border-b"><td className="p-3 font-mono">{job.session_id.slice(0, 8)}</td><td>{job.stage}</td><td>{job.status}{job.error ? ` · ${job.error}` : ""}</td><td>{job.model}</td><td>{new Date(job.created_at).toLocaleString()}</td></tr>)}
          {!jobs?.length && <tr><td className="p-3 text-muted-foreground" colSpan={5}>No review jobs yet. Jobs are created when AI review is enabled and class events arrive.</td></tr>}
        </tbody></table></div>
      </section>
      <section className="mt-8 space-y-3">
        <h2 className="text-lg font-semibold">Findings</h2>
        <div className="space-y-3">{(findings ?? []).map((finding) => <article key={finding.id} className="rounded-lg border p-4">
          <div className="flex flex-wrap items-center justify-between gap-2"><p className="font-medium">{finding.current_status} → {finding.proposed_status}</p><span className="text-xs text-muted-foreground">{finding.model} · {(finding.confidence * 100).toFixed(1)}% · {finding.resolution}</span></div>
          <p className="mt-2 text-sm">{finding.reason}</p>
          <p className="mt-2 text-xs text-muted-foreground">Student {finding.student_id} · Session {finding.session_id.slice(0, 8)} · Evidence: {finding.evidence_event_ids.join(", ") || "none"}</p>
          {finding.resolution === "pending" && <div className="mt-3"><FindingActions id={finding.id} /></div>}
        </article>)}
          {!findings?.length && <p className="rounded-lg border p-4 text-sm text-muted-foreground">No findings to review.</p>}
        </div>
      </section>
    </>
  );
}

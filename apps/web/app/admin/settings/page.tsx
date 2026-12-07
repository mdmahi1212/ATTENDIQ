import Link from "next/link";
import { PageHeader } from "@/components/app-shell";
import { demoPolicy } from "@/lib/demo";
import { createClient } from "@/lib/supabase/server";
import { aiReviewSchema, demoPolicySchema, policySchema, policyWithTimingPercentages, type AiReviewSettings, type Policy } from "@/lib/validation";
import { PolicyForm } from "./policy-form";
import { DemoPolicyForm } from "./demo-policy-form";
import { AiReviewForm } from "./ai-review-form";

export default async function SettingsPage() {
  const supabase = await createClient();
  const [{ data }, { data: demoData }, { data: aiData }] = await Promise.all([
    supabase.from("settings").select("value, updated_at").eq("key", "policy").maybeSingle(),
    supabase.from("settings").select("value, updated_at").eq("key", "demo_policy").maybeSingle(),
    supabase.from("settings").select("value, updated_at").eq("key", "ai_review").maybeSingle(),
  ]);
  const parsed = policySchema.safeParse(policyWithTimingPercentages(data?.value));
  const demoParsed = demoData?.value ? demoPolicySchema.safeParse(demoPolicy(demoData.value)) : null;
  const effectiveDemo = demoParsed?.success ? demoParsed.data : demoPolicy();
  const aiParsed = aiReviewSchema.safeParse(aiData?.value ?? {
    mode: "off", provider: "ollama", model: "qwen2.5:3b", live_checks: true, auto_apply_min_confidence: 0.98,
  });
  return (
    <>
      <PageHeader
        title="Settings"
        description="Default attendance policy. Each session copies settings when it starts, so changes never rewrite history."
      />
      <Link href="/admin/settings/class-timing" className="mb-6 block rounded-xl border p-4 transition-colors hover:bg-muted/50">
        <span className="font-medium">Class timing percentages</span>
        <span className="mt-1 block text-sm text-muted-foreground">Set when attendance and count checks run as a percentage of each class.</span>
      </Link>
      {parsed.success ? (
        <PolicyForm policy={parsed.data as Policy} updatedAt={data?.updated_at ?? null} />
      ) : (
        <p className="text-sm text-destructive">The stored policy is invalid: {parsed.error.issues[0]?.message}</p>
      )}
      <section id="demo-rules" className="mt-8 space-y-4">
        <PageHeader
          title="Demo class rules"
          description="Separate timing and verification overrides for short demo classes (5, 10, and 15 minutes). Full classes continue to use the normal policy above."
        />
        <DemoPolicyForm policy={effectiveDemo} updatedAt={demoData?.updated_at ?? null} />
      </section>
      <section className="mt-8 space-y-4">
        <PageHeader title="AI attendance review" description="Review ordered class events with a local Ollama model, or any opencode model. Attendance rules remain authoritative unless an eligible finding is approved or auto-applied." />
        {aiParsed.success ? <AiReviewForm settings={aiParsed.data as AiReviewSettings} updatedAt={aiData?.updated_at ?? null} /> :
          <p className="text-sm text-destructive">The stored AI review settings are invalid: {aiParsed.error.issues[0]?.message}</p>}
      </section>
    </>
  );
}

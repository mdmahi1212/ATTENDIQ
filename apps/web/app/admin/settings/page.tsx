import { PageHeader } from "@/components/app-shell";
import { createClient } from "@/lib/supabase/server";
import { aiReviewSchema, policySchema, type AiReviewSettings, type Policy } from "@/lib/validation";
import { PolicyForm } from "./policy-form";
import { AiReviewForm } from "./ai-review-form";

export default async function SettingsPage() {
  const supabase = await createClient();
  const { data } = await supabase.from("settings").select("value, updated_at").eq("key", "policy").maybeSingle();
  const { data: aiData } = await supabase.from("settings").select("value, updated_at").eq("key", "ai_review").maybeSingle();
  const parsed = policySchema.safeParse(data?.value);
  const aiParsed = aiReviewSchema.safeParse(aiData?.value ?? {
    mode: "off", model: "qwen2.5:3b", live_checks: true, auto_apply_min_confidence: 0.98,
  });
  return (
    <>
      <PageHeader
        title="Settings"
        description="Default attendance policy. Each session copies it when it starts, so changes never rewrite history."
      />
      {parsed.success ? (
        <PolicyForm policy={parsed.data as Policy} updatedAt={data?.updated_at ?? null} />
      ) : (
        <p className="text-sm text-destructive">The stored policy is invalid: {parsed.error.issues[0]?.message}</p>
      )}
      <section className="mt-8 space-y-4">
        <PageHeader title="AI attendance review" description="Review ordered class events with a local Ollama model. Attendance rules remain authoritative unless an eligible finding is approved or auto-applied." />
        {aiParsed.success ? <AiReviewForm settings={aiParsed.data as AiReviewSettings} updatedAt={aiData?.updated_at ?? null} /> :
          <p className="text-sm text-destructive">The stored AI review settings are invalid: {aiParsed.error.issues[0]?.message}</p>}
      </section>
    </>
  );
}

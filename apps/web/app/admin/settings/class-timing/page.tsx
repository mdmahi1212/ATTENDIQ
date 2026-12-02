import Link from "next/link";
import { PageHeader } from "@/components/app-shell";
import { createClient } from "@/lib/supabase/server";
import { classTimingSchema, policyWithTimingPercentages } from "@/lib/validation";
import { ClassTimingForm } from "../class-timing-form";

export default async function ClassTimingPage() {
  const supabase = await createClient();
  const { data } = await supabase.from("settings").select("value, updated_at").eq("key", "policy").maybeSingle();
  const parsed = classTimingSchema.safeParse(policyWithTimingPercentages(data?.value));
  return (
    <>
      <PageHeader
        title="Class timing percentages"
        description="Set attendance checkpoints as a share of each session. A short demo video and a full university class follow the same timeline proportions."
      />
      <Link href="/admin/settings" className="mb-4 inline-flex text-sm text-primary hover:underline">← Back to Settings</Link>
      {parsed.success ? (
        <ClassTimingForm settings={parsed.data} updatedAt={data?.updated_at ?? null} />
      ) : (
        <p className="text-sm text-destructive">The stored class timing values are invalid: {parsed.error.issues[0]?.message}</p>
      )}
    </>
  );
}

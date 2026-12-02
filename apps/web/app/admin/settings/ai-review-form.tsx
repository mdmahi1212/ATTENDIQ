"use client";

import { ActionForm, SelectField, SubmitButton, TextField } from "@/components/form";
import { fmtSeoul } from "@/lib/time";
import type { AiReviewSettings } from "@/lib/validation";
import { saveAiReview } from "./actions";

export function AiReviewForm({ settings, updatedAt }: { settings: AiReviewSettings; updatedAt: string | null }) {
  return (
    <ActionForm action={saveAiReview} resetOnSuccess={false} className="space-y-4 rounded-lg border p-4">
      {(state) => (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            <SelectField name="mode" label="Review behavior" defaultValue={settings.mode} state={state} options={[
              { value: "off", label: "Off" }, { value: "recommend", label: "Recommend corrections" },
              { value: "auto_apply", label: "Auto-apply eligible corrections" },
            ]} />
            <SelectField name="model" label="Local model" defaultValue={settings.model} state={state} options={[
              { value: "qwen2.5:3b", label: "Qwen2.5 3B (default)" },
              { value: "qwen2.5:3b-omb-32k", label: "Qwen2.5 3B OMB 32K" },
              { value: "qwen3.5:9b", label: "Qwen3.5 9B" },
              { value: "qwen3.5:9b-omb-64k", label: "Qwen3.5 9B OMB 64K" },
            ]} />
            <TextField name="auto_apply_min_confidence" label="Auto-apply confidence floor (0.98–1.00)" type="number" step="0.01" min="0.98" max="1" defaultValue={settings.auto_apply_min_confidence} state={state} />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" name="live_checks" defaultChecked={settings.live_checks} />
            Check during class when the edge GPU has spare capacity
          </label>
          <p className="text-xs text-muted-foreground">Install the selected model in Ollama on the edge laptop. If a live check is deferred because the GPU is busy, it is reviewed after class. Auto-apply excludes manual, appealed, locked, excused, and left-early records.</p>
          <div className="flex items-center gap-3"><SubmitButton>Save AI settings</SubmitButton><span className="text-xs text-muted-foreground">Last saved {fmtSeoul(updatedAt)}</span></div>
        </>
      )}
    </ActionForm>
  );
}

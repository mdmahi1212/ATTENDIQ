"use client";

import { useState } from "react";
import { ActionForm, FieldError, SelectField, SubmitButton, TextField } from "@/components/form";
import { fmtSeoul } from "@/lib/time";
import type { AiReviewSettings } from "@/lib/validation";
import { saveAiReview } from "./actions";

/** value = "provider|model". opencode/* models are opencode's free cloud models; ollama/* run on this laptop. */
const ENGINES = [
  { value: "ollama|qwen2.5:3b", label: "Ollama (local) · Qwen2.5 3B — fits the 6 GB GPU (recommended)" },
  { value: "ollama|qwen2.5:3b-omb-32k", label: "Ollama (local) · Qwen2.5 3B OMB 32K" },
  { value: "ollama|qwen3.5:9b", label: "Ollama (local) · Qwen3.5 9B — slow, mostly on the CPU" },
  { value: "ollama|qwen3.5:9b-omb-64k", label: "Ollama (local) · Qwen3.5 9B OMB 64K — slow" },
  { value: "opencode|ollama/qwen2.5:3b", label: "opencode → ollama/qwen2.5:3b (local)" },
  { value: "opencode|ollama/qwen3.5:9b", label: "opencode → ollama/qwen3.5:9b (local)" },
  { value: "opencode|opencode/big-pickle", label: "opencode → big-pickle (cloud, free)" },
  { value: "opencode|opencode/deepseek-v4.1-flash-free", label: "opencode → deepseek-v4.1-flash-free (cloud)" },
  { value: "opencode|opencode/mimo-v2.6-flash-free", label: "opencode → mimo-v2.6-flash-free (cloud)" },
  { value: "opencode|opencode/nemotron-3.5-super-vl-free", label: "opencode → nemotron-3.5-super-vl-free (cloud)" },
  { value: "opencode|opencode/nemotron-3.5-lightning-free", label: "opencode → nemotron-3.5-lightning-free (cloud)" },
  { value: "opencode|opencode/flint-40b-free", label: "opencode → flint-40b-free (cloud)" },
  { value: "opencode|opencode/hy4-flash-free", label: "opencode → hy4-flash-free (cloud)" },
];

export function AiReviewForm({ settings, updatedAt }: { settings: AiReviewSettings; updatedAt: string | null }) {
  const current = `${settings.provider}|${settings.model}`;
  const listed = ENGINES.some((e) => e.value === current);
  const [engine, setEngine] = useState(listed ? current : "custom");
  const cloud = engine === "custom" || (engine.startsWith("opencode|") && !engine.startsWith("opencode|ollama/"));
  return (
    <ActionForm action={saveAiReview} resetOnSuccess={false} className="space-y-4 rounded-lg border p-4">
      {(state) => (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            <SelectField name="mode" label="Review behavior" defaultValue={settings.mode} state={state} options={[
              { value: "off", label: "Off" }, { value: "recommend", label: "Recommend corrections" },
              { value: "auto_apply", label: "Auto-apply eligible corrections" },
            ]} />
            <SelectField name="engine" label="AI model" value={engine} onChange={(e) => setEngine(e.currentTarget.value)} state={state}
              options={[...ENGINES, { value: "custom", label: "Other opencode model…" }]} />
            {engine === "custom" && (
              <TextField name="custom_model" label="opencode model id (run `opencode models`)" placeholder="openrouter/…"
                defaultValue={listed || settings.provider !== "opencode" ? "" : settings.model} state={state} />
            )}
            <TextField name="auto_apply_min_confidence" label="Auto-apply confidence floor (0.98–1.00)" type="number" step="0.01" min="0.98" max="1" defaultValue={settings.auto_apply_min_confidence} state={state} />
          </div>
          <FieldError state={state} name="model" />
          {cloud && (
            <p className="rounded-md border border-amber-500/50 bg-amber-500/10 p-2 text-xs">
              Cloud model: the class timeline (student IDs, statuses, event times and match scores; no names, photos or video) is sent through opencode to an outside AI service.
            </p>
          )}
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" name="live_checks" defaultChecked={settings.live_checks} />
            Check during class when the edge GPU has spare capacity (Ollama only)
          </label>
          <p className="text-xs text-muted-foreground">The edge laptop runs the review (`scripts\run-ai-review.ps1` keeps it running after class). Ollama models must be pulled in Ollama; opencode models need opencode installed on the edge laptop. Auto-apply excludes manual, appealed, locked, excused, and left-early records.</p>
          <div className="flex items-center gap-3"><SubmitButton>Save AI settings</SubmitButton><span className="text-xs text-muted-foreground">Last saved {fmtSeoul(updatedAt)}</span></div>
        </>
      )}
    </ActionForm>
  );
}

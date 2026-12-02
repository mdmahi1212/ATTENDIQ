"use client";

import { ActionForm, SubmitButton, TextField } from "@/components/form";
import { fmtSeoul } from "@/lib/time";
import type { ClassTiming } from "@/lib/validation";
import { saveClassTiming } from "./actions";

const fields: { key: keyof ClassTiming; label: string; step?: string }[] = [
  { key: "present_until_pct", label: "On-time arrival window (%)", step: "0.01" },
  { key: "late_until_pct", label: "Late arrival window ends at (%)", step: "0.01" },
  { key: "door_marks_until_pct", label: "Door camera may mark attendance until (%)", step: "0.1" },
  { key: "first_mismatch_check_pct", label: "First count check after class start (%)", step: "0.01" },
  { key: "mismatch_interval_pct", label: "Repeat count check interval (% of class)", step: "0.01" },
  { key: "verify_window_pct", label: "Student verify response window (% of class)", step: "0.01" },
  { key: "recheck_before_end_pct", label: "Final count check: percent before class end", step: "0.01" },
  { key: "recheck_window_pct", label: "Recheck response window (% of class)", step: "0.01" },
];

export function ClassTimingForm({ settings, updatedAt }: { settings: ClassTiming; updatedAt: string | null }) {
  return (
    <ActionForm action={saveClassTiming} resetOnSuccess={false} className="space-y-5">
      {(state) => (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            {fields.map((field) => (
              <TextField
                key={field.key}
                name={field.key}
                label={field.label}
                type="number"
                step={field.step ?? "0.01"}
                min={field.key === "door_marks_until_pct" ? 1 : 0}
                max={100}
                defaultValue={settings[field.key]}
                state={state}
              />
            ))}
          </div>
          <div className="rounded-lg bg-muted/50 p-3 text-sm text-muted-foreground">
            <p><strong>90-minute class:</strong> 11.11% is about 10 minutes; 33.33% is 30 minutes; the last 5.56% is the final 5 minutes.</p>
            <p className="mt-1"><strong>6-minute demo:</strong> those same points are about 40 seconds, 2 minutes, and the final 20 seconds. The database timer runs each minute; stable room-count samples also trigger count checks during short demos. Response windows keep at least one minute.</p>
          </div>
          <div className="flex items-center gap-3">
            <SubmitButton>Save class timing</SubmitButton>
            <span className="text-xs text-muted-foreground">Last saved {fmtSeoul(updatedAt)}</span>
          </div>
        </>
      )}
    </ActionForm>
  );
}

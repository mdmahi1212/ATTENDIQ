"use client";

import Link from "next/link";
import { ActionForm, SubmitButton, TextField } from "@/components/form";
import { fmtSeoul } from "@/lib/time";
import type { DemoPolicy } from "@/lib/validation";
import { saveDemoPolicy } from "./actions";

type Field = { key: keyof DemoPolicy; label: string; step?: string; min?: number; max?: number };

const TIMING_FIELDS: Field[] = [
  { key: "present_until_pct", label: "On-time arrival window (%)", step: "0.01", min: 0, max: 100 },
  { key: "late_until_pct", label: "Late arrival window ends at (%)", step: "0.01", min: 0, max: 100 },
  { key: "door_marks_until_pct", label: "Door camera may mark attendance until (%)", step: "0.1", min: 1, max: 100 },
  { key: "first_mismatch_check_pct", label: "First count check after start (%)", step: "0.01", min: 0, max: 100 },
  { key: "mismatch_interval_pct", label: "Repeat count check interval (%)", step: "0.01", min: 0.1, max: 100 },
  { key: "verify_window_pct", label: "Student verify response window (%)", step: "0.01", min: 0.1, max: 100 },
  { key: "recheck_before_end_pct", label: "Final count check before end (%)", step: "0.01", min: 0.1, max: 100 },
  { key: "recheck_window_pct", label: "Recheck response window (%)", step: "0.01", min: 0.1, max: 100 },
];

const OVERRIDE_FIELDS: Field[] = [
  { key: "staff_count", label: "Staff counted in room", step: "1", min: 0, max: 10 },
  { key: "count_tolerance", label: "Count tolerance (people)", step: "1", min: 0, max: 10 },
  { key: "verify_threshold", label: "Self-verify threshold", step: "0.01", min: 0, max: 1 },
  { key: "gps_max_accuracy_m", label: "Max GPS accuracy (m)", step: "1", min: 5, max: 200 },
  { key: "qr_slot_seconds", label: "QR rotates every (s)", step: "1", min: 10, max: 120 },
];

export function DemoPolicyForm({ policy, updatedAt }: { policy: DemoPolicy; updatedAt: string | null }) {
  return (
    <ActionForm action={saveDemoPolicy} resetOnSuccess={false} className="space-y-5">
      {(state) => (
        <>
          <fieldset className="rounded-lg border p-4">
            <legend className="px-1 text-sm font-medium">Demo timing (% of demo length)</legend>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {TIMING_FIELDS.map((field) => (
                <TextField
                  key={field.key}
                  name={field.key}
                  label={field.label}
                  type="number"
                  step={field.step ?? "0.01"}
                  min={field.min}
                  max={field.max}
                  defaultValue={policy[field.key]}
                  state={state}
                />
              ))}
            </div>
          </fieldset>

          <fieldset className="rounded-lg border p-4">
            <legend className="px-1 text-sm font-medium">Demo room &amp; verification overrides</legend>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {OVERRIDE_FIELDS.map((field) => (
                <TextField
                  key={field.key}
                  name={field.key}
                  label={field.label}
                  type="number"
                  step={field.step ?? "1"}
                  min={field.min}
                  max={field.max}
                  defaultValue={policy[field.key]}
                  state={state}
                />
              ))}
            </div>
          </fieldset>

          <div className="rounded-lg bg-muted/50 p-3 text-sm text-muted-foreground">
            <p>Applies to short demo classes (5, 10, and 15 minutes) started from <Link href="/admin/demo" className="text-primary underline-offset-4 hover:underline">Admin → Demo</Link> or the laptop demo script. Full classes use the normal attendance policy above.</p>
          </div>

          <div className="flex items-center gap-3">
            <SubmitButton>Save demo rules</SubmitButton>
            <span className="text-xs text-muted-foreground">
              {updatedAt ? `Last saved ${fmtSeoul(updatedAt)}` : "Using built-in defaults (not customized yet)"}
            </span>
          </div>
        </>
      )}
    </ActionForm>
  );
}

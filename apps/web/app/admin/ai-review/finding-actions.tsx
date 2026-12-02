"use client";

import { ActionForm, SubmitButton } from "@/components/form";
import { resolveAiFinding } from "./actions";

export function FindingActions({ id }: { id: string }) {
  return (
    <div className="flex gap-2">
      <ActionForm action={resolveAiFinding} className="contents">{() => <><input type="hidden" name="finding_id" value={id} /><input type="hidden" name="decision" value="apply" /><SubmitButton>Apply correction</SubmitButton></>}</ActionForm>
      <ActionForm action={resolveAiFinding} className="contents">{() => <><input type="hidden" name="finding_id" value={id} /><input type="hidden" name="decision" value="reject" /><SubmitButton variant="outline">Dismiss</SubmitButton></>}</ActionForm>
    </div>
  );
}

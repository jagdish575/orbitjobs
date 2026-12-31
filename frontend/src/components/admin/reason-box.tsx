"use client";

import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Field, Textarea } from "@/components/ui/field";

/** An inline box asking for the reason an action is taken (it goes to the audit log). */
export function ReasonBox({ submitLabel, busy, onSubmit, children }: { submitLabel: string; busy: boolean; onSubmit: (reason: string) => void; children?: ReactNode }) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  function submit() {
    if (reason.trim().length < 3) {
      setError("Give a reason of at least 3 characters.");
      return;
    }
    setError(null);
    onSubmit(reason.trim());
  }
  return (
    <div className="space-y-3 rounded-md p-4 ring-1 ring-line">
      {children}
      <Field label="Reason" error={error ?? undefined} hint="Recorded in the audit log.">
        {(id, d) => <Textarea id={id} aria-describedby={d} aria-invalid={!!error} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />}
      </Field>
      <Button type="button" variant="danger" size="sm" loading={busy} onClick={submit}>{submitLabel}</Button>
    </div>
  );
}

export function useAction() {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  async function run(key: string, fn: () => Promise<unknown>) {
    setBusy(key);
    setError(null);
    try {
      await fn();
      return true;
    } catch (err) {
      setError(err instanceof Error && err.message ? err.message : "That didn't work. Try again.");
      return false;
    } finally {
      setBusy(null);
    }
  }
  return { busy, error, run };
}

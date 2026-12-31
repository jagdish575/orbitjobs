"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input, Textarea } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { useRouter } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";

const APPROVABLE = ["needs_review", "draft", "pending_verification"];
const OPEN = ["active", "verified"];

/** Moderation buttons for one job. The server re-checks every transition. */
export function JobActions({ id, status }: { id: string; status: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [reasonError, setReasonError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  async function act(action: string, json?: object, success?: string) {
    setBusy(action);
    setError(null);
    setDone(null);
    try {
      const result = await apiFetch<{ outcome?: string }>(`/admin/jobs/${id}/${action}`, json ? { method: "POST", json } : { method: "POST" });
      setDone(success ?? (result && result.outcome ? `Apply link check: ${result.outcome}.` : null));
      setRejecting(false);
      setConfirmDelete(false);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error && err.message ? err.message : "That didn't work. Try again.");
    } finally {
      setBusy(null);
    }
  }

  function reject() {
    if (reason.trim().length < 3) {
      setReasonError("Give a reason of at least 3 characters.");
      return;
    }
    setReasonError(null);
    void act("reject", { reason: reason.trim() });
  }

  if (status === "deleted") {
    return (
      <div className="space-y-3">
        {error && <Alert>{error}</Alert>}
        <Button type="button" variant="secondary" size="sm" loading={busy === "restore"} onClick={() => act("restore")}>Restore</Button>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {error && <Alert>{error}</Alert>}
      {done && <Alert tone="success">{done}</Alert>}
      <div className="flex flex-wrap gap-2">
        {APPROVABLE.includes(status) && (
          <Button type="button" size="sm" loading={busy === "approve"} onClick={() => act("approve")}>Approve</Button>
        )}
        {status !== "rejected" && (
          <Button type="button" variant="secondary" size="sm" onClick={() => setRejecting((v) => !v)} aria-expanded={rejecting}>Reject…</Button>
        )}
        {OPEN.includes(status) && (
          <Button type="button" variant="secondary" size="sm" loading={busy === "expire"} onClick={() => act("expire")}>Expire</Button>
        )}
        <Button type="button" variant="secondary" size="sm" loading={busy === "reverify"} onClick={() => act("reverify")}>Re-check apply link</Button>
        <Button type="button" variant="danger" size="sm" onClick={() => setConfirmDelete(true)}>Delete</Button>
      </div>

      {rejecting && (
        <div className="space-y-3 rounded-md p-4 ring-1 ring-line">
          <Field label="Reason" error={reasonError ?? undefined} hint="Recorded in the audit log.">
            {(fid, d) => <Textarea id={fid} aria-describedby={d} aria-invalid={!!reasonError} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />}
          </Field>
          <Button type="button" variant="danger" size="sm" loading={busy === "reject"} onClick={reject}>Reject job</Button>
        </div>
      )}

      {confirmDelete && (
        <div role="group" aria-label="Confirm delete" className="space-y-3 rounded-md bg-danger/5 p-4 ring-1 ring-danger/20">
          <p className="text-sm">
            The job will be hidden from search, the job page, alerts and recommendations. You can restore it later.
          </p>
          <div className="flex gap-2">
            <Button type="button" variant="danger" size="sm" loading={busy === "delete"} onClick={() => act("delete")}>Yes, delete</Button>
            <Button type="button" variant="ghost" size="sm" onClick={() => setConfirmDelete(false)}>Cancel</Button>
          </div>
        </div>
      )}
    </div>
  );
}

type Editable = { title: string; location_text: string | null; country: string | null; application_url: string | null; description: string | null };

/** Corrects a job's main fields. Only changed fields are sent; the server validates them. */
export function JobEditForm({ id, job }: { id: string; job: Editable }) {
  const router = useRouter();
  const [values, setValues] = useState({
    title: job.title,
    location_text: job.location_text ?? "",
    country: job.country ?? "",
    application_url: job.application_url ?? "",
    description: job.description ?? "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function save() {
    const original: Record<string, string> = {
      title: job.title,
      location_text: job.location_text ?? "",
      country: job.country ?? "",
      application_url: job.application_url ?? "",
      description: job.description ?? "",
    };
    const changes = Object.fromEntries(Object.entries(values).filter(([k, v]) => v !== original[k]).map(([k, v]) => [k, v === "" ? null : v]));
    if (Object.keys(changes).length === 0) return;
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      await apiFetch(`/admin/jobs/${id}`, { method: "PATCH", json: changes });
      setSaved(true);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error && err.message ? err.message : "That didn't work. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const set = (key: keyof typeof values) => (e: { target: { value: string } }) => setValues((v) => ({ ...v, [key]: e.target.value }));
  return (
    <div className="space-y-4">
      {error && <Alert>{error}</Alert>}
      {saved && <Alert tone="success">Saved.</Alert>}
      <Field label="Title">{(fid) => <Input id={fid} value={values.title} onChange={set("title")} />}</Field>
      <div className="grid gap-4 sm:grid-cols-[1fr_6rem]">
        <Field label="Location">{(fid) => <Input id={fid} value={values.location_text} onChange={set("location_text")} />}</Field>
        <Field label="Country">{(fid) => <Input id={fid} value={values.country} maxLength={2} onChange={set("country")} />}</Field>
      </div>
      <Field label="Apply link">{(fid) => <Input id={fid} type="url" value={values.application_url} onChange={set("application_url")} />}</Field>
      <Field label="Description" hint="At least 120 characters.">{(fid, d) => <Textarea id={fid} aria-describedby={d} className="min-h-48" value={values.description} onChange={set("description")} />}</Field>
      <Button type="button" size="sm" loading={busy} onClick={save}>Save changes</Button>
    </div>
  );
}

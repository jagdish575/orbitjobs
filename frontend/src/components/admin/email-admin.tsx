"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, Select } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { useRouter } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";
import { useAction } from "./reason-box";

type Preview = { kind: string; locale: string; subject: string; html: string; text: string };

/** Renders an email template with sample data. The HTML is shown in a fully sandboxed frame. */
export function TemplatePreview({ kinds, locales }: { kinds: string[]; locales: string[] }) {
  const [kind, setKind] = useState(kinds[0] ?? "");
  const [locale, setLocale] = useState("en");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!kind) return;
    let live = true;
    apiFetch<Preview>(`/admin/email/templates/${kind}?locale=${locale}`, undefined)
      .then((p) => live && (setPreview(p), setError(null)))
      .catch(() => live && setError("Couldn't load this preview."));
    return () => {
      live = false;
    };
  }, [kind, locale]);

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Template">
          {(id) => <Select id={id} value={kind} onChange={(e) => setKind(e.target.value)}>{kinds.map((k) => <option key={k} value={k}>{k.replace(/_/g, " ")}</option>)}</Select>}
        </Field>
        <Field label="Language">
          {(id) => <Select id={id} value={locale} onChange={(e) => setLocale(e.target.value)}>{locales.map((l) => <option key={l} value={l}>{l}</option>)}</Select>}
        </Field>
      </div>
      {error && <Alert>{error}</Alert>}
      {preview && (
        <div className="space-y-3">
          <p className="text-sm"><span className="text-muted">Subject: </span><span className="font-medium">{preview.subject}</span></p>
          <iframe title="Email preview" sandbox="" srcDoc={preview.html} className="h-[32rem] w-full rounded-md bg-white ring-1 ring-line" />
          <details className="text-sm">
            <summary className="cursor-pointer text-muted">Plain-text version</summary>
            <pre className="mt-2 whitespace-pre-wrap rounded-md bg-mist p-3 text-xs">{preview.text}</pre>
          </details>
        </div>
      )}
    </div>
  );
}

export function SuppressionLift({ id, email }: { id: string; email: string }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  return (
    <span className="inline-flex items-center gap-2">
      <Button type="button" variant="secondary" size="sm" loading={busy === "lift"} aria-label={`Allow email to ${email} again`}
        onClick={async () => (await run("lift", () => apiFetch(`/admin/email/suppressions/${id}`, { method: "DELETE" }))) && router.refresh()}>
        Allow again
      </Button>
      {error && <span role="alert" className="text-xs text-danger">{error}</span>}
    </span>
  );
}

type Prefs = { digest: "off" | "daily" | "weekly"; reminders: boolean; alert_default: "instant" | "daily" | "weekly" };

/** A person's email settings. Viewing them is recorded, so they load only when asked for. */
export function UserEmailPrefs({ userId }: { userId: string }) {
  const { busy, error, run } = useAction();
  const [prefs, setPrefs] = useState<Prefs | null>(null);
  const [saved, setSaved] = useState(false);

  if (!prefs) {
    return (
      <div className="space-y-2">
        {error && <Alert>{error}</Alert>}
        <Button type="button" variant="secondary" size="sm" loading={busy === "load"}
          onClick={() => run("load", async () => setPrefs(await apiFetch<Prefs>(`/admin/email/users/${userId}/preferences`, undefined)))}>
          Show email settings
        </Button>
        <p className="text-xs text-subtle">Viewing them is recorded in the audit log.</p>
      </div>
    );
  }
  const save = () =>
    run("save", async () => {
      setPrefs(await apiFetch<Prefs>(`/admin/email/users/${userId}/preferences`, { method: "PUT", json: prefs }));
      setSaved(true);
    });
  return (
    <div className="space-y-4">
      {error && <Alert>{error}</Alert>}
      {saved && <Alert tone="success">Saved.</Alert>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Job digest">
          {(id) => <Select id={id} value={prefs.digest} onChange={(e) => setPrefs({ ...prefs, digest: e.target.value as Prefs["digest"] })}><option value="off">off</option><option value="daily">daily</option><option value="weekly">weekly</option></Select>}
        </Field>
        <Field label="New alerts send">
          {(id) => <Select id={id} value={prefs.alert_default} onChange={(e) => setPrefs({ ...prefs, alert_default: e.target.value as Prefs["alert_default"] })}><option value="instant">instant</option><option value="daily">daily</option><option value="weekly">weekly</option></Select>}
        </Field>
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={prefs.reminders} onChange={(e) => setPrefs({ ...prefs, reminders: e.target.checked })} /> Profile reminders
      </label>
      <Button type="button" size="sm" loading={busy === "save"} onClick={save}>Save email settings</Button>
    </div>
  );
}

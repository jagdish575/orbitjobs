"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { useRouter } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";
import { useAction } from "./reason-box";

type CompanyFields = {
  id?: string;
  name: string;
  website: string | null;
  industry: string | null;
  country: string | null;
  city: string | null;
  description: string | null;
  verification_status?: string;
};

const FIELDS = ["name", "website", "industry", "country", "city", "description"] as const;
const STATUSES = ["unverified", "pending", "verified", "rejected"];

/** Edits a company (existing: PATCH with only changed fields) or creates one (no id). */
export function CompanyAdminForm({ company }: { company?: CompanyFields }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  const start = { name: "", website: "", industry: "", country: "", city: "", description: "", verification_status: "unverified", ...strip(company) };
  const [values, setValues] = useState(start);
  const [saved, setSaved] = useState(false);
  const set = (key: keyof typeof values) => (e: { target: { value: string } }) => setValues((v) => ({ ...v, [key]: e.target.value }));

  async function save() {
    setSaved(false);
    if (company?.id) {
      const changes: Record<string, string | null> = {};
      for (const key of [...FIELDS, "verification_status"] as const) {
        if (values[key] !== start[key]) changes[key] = values[key] === "" ? null : values[key];
      }
      if (Object.keys(changes).length === 0) return;
      const ok = await run("save", () => apiFetch(`/admin/companies/${company.id}`, { method: "PATCH", json: changes }));
      if (ok) {
        setSaved(true);
        router.refresh();
      }
    } else {
      const body = Object.fromEntries(FIELDS.map((k) => [k, values[k] === "" ? null : values[k]]));
      const ok = await run("save", async () => {
        const created = await apiFetch<{ id: string }>("/admin/companies", { method: "POST", json: body });
        router.push(`/admin/companies/${created.id}`);
      });
      if (ok) router.refresh();
    }
  }

  const leavingVerified = company?.verification_status === "verified" && values.verification_status !== "verified";
  return (
    <div className="space-y-4">
      {error && <Alert>{error}</Alert>}
      {saved && <Alert tone="success">Saved.</Alert>}
      <Field label="Name">{(id) => <Input id={id} value={values.name} onChange={set("name")} />}</Field>
      <Field label="Website">{(id) => <Input id={id} type="url" value={values.website} onChange={set("website")} />}</Field>
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Industry">{(id) => <Input id={id} value={values.industry} onChange={set("industry")} />}</Field>
        <Field label="Country">{(id) => <Input id={id} value={values.country} maxLength={2} onChange={set("country")} />}</Field>
        <Field label="City">{(id) => <Input id={id} value={values.city} onChange={set("city")} />}</Field>
      </div>
      <Field label="Description">{(id) => <Textarea id={id} value={values.description} onChange={set("description")} />}</Field>
      {company?.id && (
        <Field label="Verification" hint={leavingVerified ? undefined : "Verifying republishes employer jobs that still pass their checks."}>
          {(id) => (
            <Select id={id} value={values.verification_status} onChange={set("verification_status")}>
              {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
            </Select>
          )}
        </Field>
      )}
      {leavingVerified && <Alert tone="info">Live employer jobs go back to review until the company is verified again. No email is sent from this form.</Alert>}
      <Button type="button" size="sm" loading={busy === "save"} onClick={save}>{company?.id ? "Save company" : "Create company"}</Button>
    </div>
  );
}

function strip(company?: CompanyFields) {
  if (!company) return {};
  const out: Record<string, string> = {};
  for (const key of [...FIELDS, "verification_status"] as const) out[key] = (company[key] as string | null | undefined) ?? "";
  return out;
}

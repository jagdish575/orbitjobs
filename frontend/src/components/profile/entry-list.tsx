"use client";

import { Plus, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Field, Input, Textarea } from "@/components/ui/field";

type Kind = "experience" | "education" | "certifications" | "projects";
type FieldDef = { key: string; label: string; type?: "text" | "textarea" | "checkbox" | "number" | "month"; wide?: boolean };
export type Entry = Record<string, string | boolean>;

const blank: Record<Kind, Entry> = {
  experience: { title: "", company: "", location: "", start: "", end: "", current: false, description: "" },
  education: { institution: "", degree: "", field: "", start_year: "", end_year: "" },
  certifications: { name: "", issuer: "", year: "", url: "" },
  projects: { name: "", description: "", url: "" },
};

export function EntryList({ kind, entries, onChange }: { kind: Kind; entries: Entry[]; onChange: (entries: Entry[]) => void }) {
  const t = useTranslations("profile");
  const fields: Record<Kind, FieldDef[]> = {
    experience: [
      { key: "title", label: t("jobTitle") }, { key: "company", label: t("company") },
      { key: "location", label: t("location") }, { key: "start", label: t("start"), type: "month" },
      { key: "end", label: t("end"), type: "month" }, { key: "current", label: t("current"), type: "checkbox" },
      { key: "description", label: t("description"), type: "textarea", wide: true },
    ],
    education: [
      { key: "institution", label: t("institution"), wide: true }, { key: "degree", label: t("degree") },
      { key: "field", label: t("field") }, { key: "start_year", label: t("startYear"), type: "number" },
      { key: "end_year", label: t("endYear"), type: "number" },
    ],
    certifications: [
      { key: "name", label: t("certName") }, { key: "issuer", label: t("issuer") },
      { key: "year", label: t("year"), type: "number" }, { key: "url", label: t("url") },
    ],
    projects: [
      { key: "name", label: t("projectName") }, { key: "url", label: t("url") },
      { key: "description", label: t("description"), type: "textarea", wide: true },
    ],
  };
  const addLabel = { experience: t("addExperience"), education: t("addEducation"), certifications: t("addCertification"), projects: t("addProject") }[kind];

  const update = (i: number, key: string, value: string | boolean) => onChange(entries.map((e, j) => (j === i ? { ...e, [key]: value } : e)));

  return (
    <div className="space-y-4">
      {entries.map((entry, i) => (
        <fieldset key={i} className="relative rounded-[var(--radius-panel)] p-4 ring-1 ring-line sm:p-5">
          <div className="grid gap-4 sm:grid-cols-2">
            {fields[kind].map((f) =>
              f.type === "checkbox" ? (
                <label key={f.key} className="flex items-center gap-2 self-end pb-3 text-sm">
                  <input type="checkbox" className="size-4 accent-electric" checked={Boolean(entry[f.key])} onChange={(e) => update(i, f.key, e.target.checked)} />
                  {f.label}
                </label>
              ) : (
                <div key={f.key} className={f.wide ? "sm:col-span-2" : undefined}>
                  <Field label={f.label}>
                    {(id) =>
                      f.type === "textarea" ? (
                        <Textarea id={id} rows={3} value={String(entry[f.key] ?? "")} onChange={(e) => update(i, f.key, e.target.value)} />
                      ) : (
                        <Input
                          id={id}
                          value={String(entry[f.key] ?? "")}
                          inputMode={f.type === "number" ? "numeric" : undefined}
                          placeholder={f.type === "month" ? "2024-01" : undefined}
                          disabled={f.key === "end" && Boolean(entry.current)}
                          onChange={(e) => update(i, f.key, e.target.value)}
                        />
                      )
                    }
                  </Field>
                </div>
              ),
            )}
          </div>
          <div className="mt-3 flex justify-end">
            <Button type="button" variant="ghost" size="sm" onClick={() => onChange(entries.filter((_, j) => j !== i))}>
              <Trash2 className="size-4" aria-hidden />
              {t("remove")}
            </Button>
          </div>
        </fieldset>
      ))}
      <Button type="button" variant="secondary" onClick={() => onChange([...entries, { ...blank[kind] }])}>
        <Plus className="size-4" aria-hidden />
        {addLabel}
      </Button>
    </div>
  );
}

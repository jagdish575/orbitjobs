"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { EntryList, type Entry } from "@/components/profile/entry-list";
import { TagInput } from "@/components/profile/tag-input";
import { Button } from "@/components/ui/button";
import { Field, Input, Textarea } from "@/components/ui/field";
import { Alert, Badge } from "@/components/ui/misc";
import { ApiError, apiFetch } from "@/lib/api";
import type { Extraction } from "@/lib/candidate";
import type { CandidateProfile } from "@/lib/types";

const SCALARS = ["full_name", "phone", "country", "city", "current_title", "years_experience", "summary", "linkedin_url", "github_url", "portfolio_url"] as const;
const LISTS = ["skills", "experience", "education", "certifications", "projects"] as const;
type Scalar = (typeof SCALARS)[number];
type ListName = (typeof LISTS)[number];
type EntryKind = Exclude<ListName, "skills">;

const text = (v: unknown) => (v == null ? "" : String(v));
const toEntries = (rows: Record<string, unknown>[] = []): Entry[] =>
  rows.map((row) => Object.fromEntries(Object.entries(row).map(([k, v]) => [k, typeof v === "boolean" ? v : text(v)])));
const fromEntries = (rows: Entry[], numeric: string[]) =>
  rows.map((row) => Object.fromEntries(Object.entries(row).map(([k, v]) => {
    if (typeof v === "boolean") return [k, v];
    const s = v.trim();
    return [k, !s ? null : numeric.includes(k) ? Number(s) : s];
  })));
const NUMERIC: Record<EntryKind, string[]> = { experience: [], education: ["start_year", "end_year"], certifications: ["year"], projects: [] };

/** Every extracted field is editable and nothing is saved until "Save to profile".
 *  A field is pre-ticked only when the profile doesn't have a value for it yet. */
export function ReviewForm({ extraction, onDone }: { extraction: Extraction; onDone: (profile: CandidateProfile | null) => void }) {
  const t = useTranslations("resume");
  const tp = useTranslations("profile");
  const to = useTranslations("onboarding");
  const te = useTranslations("errors");
  const { fields, current, sources } = extraction;

  const labels: Record<Scalar, string> = {
    full_name: t("fullName"), phone: tp("phone"), country: to("country"), city: to("city"),
    current_title: tp("currentTitle"), years_experience: tp("yearsExperience"), summary: tp("summary"),
    linkedin_url: tp("linkedin"), github_url: tp("github"), portfolio_url: tp("portfolio"),
  };
  const present = SCALARS.filter((k) => text(fields[k]).trim() !== "");
  const currentValue = (k: Scalar) => text((current as unknown as Record<string, unknown>)[k]);

  const [values, setValues] = useState<Record<string, string>>(() => Object.fromEntries(present.map((k) => [k, text(fields[k])])));
  const [use, setUse] = useState<Record<string, boolean>>(() => Object.fromEntries(present.map((k) => [k, currentValue(k).trim() === ""])));
  const [skills, setSkills] = useState<string[]>(fields.skills ?? []);
  const [entries, setEntries] = useState<Record<EntryKind, Entry[]>>(() => ({
    experience: toEntries(fields.experience), education: toEntries(fields.education),
    certifications: toEntries(fields.certifications), projects: toEntries(fields.projects),
  }));
  const lists = LISTS.filter((l) => (l === "skills" ? (fields.skills ?? []).length > 0 : (fields[l] ?? []).length > 0));
  const [useList, setUseList] = useState<Record<string, boolean>>(() => Object.fromEntries(lists.map((l) => [l, true])));
  const [mode, setMode] = useState<Record<string, "add" | "replace">>(() => Object.fromEntries(lists.map((l) => [l, "add"])));
  const [state, setState] = useState<{ busy: boolean; done: boolean; errors: string[] }>({ busy: false, done: false, errors: [] });

  const listTitle: Record<ListName, string> = { skills: tp("skills"), experience: tp("experience"), education: tp("education"), certifications: tp("certifications"), projects: tp("projects") };

  async function save() {
    const payload: Record<string, unknown> = {};
    for (const k of present) {
      if (!use[k]) continue;
      const v = values[k].trim();
      payload[k] = v === "" ? null : k === "years_experience" ? Number(v) : v;
    }
    const modes: Record<string, string> = {};
    for (const l of lists) {
      if (!useList[l]) continue;
      payload[l] = l === "skills" ? skills : fromEntries(entries[l as EntryKind], NUMERIC[l as EntryKind]);
      modes[l] = mode[l];
    }
    setState({ busy: true, done: false, errors: [] });
    try {
      const profile = await apiFetch<CandidateProfile>(`/candidate/resumes/${extraction.resume_id}/apply`, { method: "POST", json: { fields: payload, lists: modes } });
      setState({ busy: false, done: true, errors: [] });
      onDone(profile);
    } catch (err) {
      const errors = err instanceof ApiError && err.code === "validation"
        ? Object.entries(err.fields).map(([f, m]) => `${f.replace(/^fields\./, "").replace(/\./g, " › ")}: ${m}`)
        : [err instanceof ApiError && err.code === "network" ? te("network") : te("generic")];
      setState({ busy: false, done: false, errors });
    }
  }

  async function discard() {
    await apiFetch(`/candidate/resumes/${extraction.resume_id}/discard`, { method: "POST" }).catch(() => null);
    onDone(null);
  }

  const aiBadge = (key: string) => sources[key] === "ai" ? <Badge tone="blue">{t("fromAi")}</Badge> : null;

  return (
    <section className="space-y-8" aria-labelledby="review-heading">
      <div>
        <h2 id="review-heading" className="text-xl font-semibold">{t("reviewHeading")}</h2>
        <p className="mt-1 text-sm text-muted">{t("reviewIntro")}</p>
      </div>
      {extraction.scan_status === "skipped" && <Alert tone="info">{t("notScanned")}</Alert>}
      {extraction.ai_unavailable && <Alert tone="info">{t("aiUnavailable")}</Alert>}
      {extraction.ai_used && <p className="text-sm text-muted">{t("aiUsedNote")}</p>}

      {present.length > 0 && (
        <div className="divide-y divide-line rounded-[var(--radius-panel)] ring-1 ring-line">
          {present.map((k) => {
            const now = currentValue(k);
            return (
              <div key={k} className="grid gap-3 p-4 sm:grid-cols-[auto_1fr] sm:items-start">
                <input
                  type="checkbox" className="mt-9 size-4 accent-electric"
                  aria-label={t("useThis", { field: labels[k] })}
                  checked={use[k]} onChange={(e) => setUse((u) => ({ ...u, [k]: e.target.checked }))}
                />
                <div>
                  <Field label={labels[k]} hint={now ? t("inProfile", { value: now }) : t("notInProfile")}>
                    {(id, d) => k === "summary"
                      ? <Textarea id={id} aria-describedby={d} rows={3} value={values[k]} onChange={(e) => setValues((v) => ({ ...v, [k]: e.target.value }))} />
                      : <Input id={id} aria-describedby={d} value={values[k]} onChange={(e) => setValues((v) => ({ ...v, [k]: e.target.value }))} />}
                  </Field>
                  <div className="mt-1">{aiBadge(k)}</div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {lists.map((l) => (
        <fieldset key={l} className="space-y-4 border-t border-line pt-6">
          <legend className="flex items-center gap-3 text-lg font-semibold">
            {listTitle[l]} {aiBadge(l)}
          </legend>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="size-4 accent-electric" checked={useList[l]} onChange={(e) => setUseList((u) => ({ ...u, [l]: e.target.checked }))} />
            {t("useList")}
          </label>
          <div className="flex flex-wrap gap-4 text-sm" role="radiogroup" aria-label={listTitle[l]}>
            {(["add", "replace"] as const).map((m) => (
              <label key={m} className="flex items-center gap-2">
                <input type="radio" name={`mode-${l}`} className="accent-electric" checked={mode[l] === m} onChange={() => setMode((s) => ({ ...s, [l]: m }))} />
                {t(`${m}.${l}`)}
              </label>
            ))}
          </div>
          {l === "skills"
            ? <TagInput label={tp("skills")} values={skills} onChange={setSkills} max={50} />
            : <EntryList kind={l as EntryKind} entries={entries[l as EntryKind]} onChange={(rows) => setEntries((s) => ({ ...s, [l]: rows }))} />}
        </fieldset>
      ))}

      {present.length === 0 && lists.length === 0 && <Alert tone="info">{t("nothingFound")}</Alert>}
      {state.errors.length > 0 && <Alert>{state.errors.map((e) => <div key={e}>{e}</div>)}</Alert>}
      {state.done && <p role="status" className="font-medium text-success">{t("saved")}</p>}
      <div className="flex flex-wrap gap-3">
        <Button type="button" size="lg" loading={state.busy} onClick={save}>{t("save")}</Button>
        <Button type="button" variant="ghost" onClick={discard}>{t("discard")}</Button>
      </div>
    </section>
  );
}

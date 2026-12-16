"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { CountrySelect } from "@/components/forms/country-select";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { ApiError, apiFetch } from "@/lib/api";
import { CURRENCY_CODES } from "@/lib/countries";
import type { CandidateProfile } from "@/lib/types";
import { CompletionRing } from "./completion-ring";
import { EntryList, type Entry } from "./entry-list";
import { ImageUpload } from "./image-upload";
import { TagInput } from "./tag-input";

type Draft = Record<string, string>;
const TEXT_FIELDS = ["headline", "phone", "country", "city", "current_title", "years_experience", "summary", "portfolio_url", "linkedin_url", "github_url", "preferred_salary_min", "preferred_salary_currency", "preferred_salary_period", "availability"] as const;
const NUMBER_FIELDS = new Set(["years_experience", "preferred_salary_min"]);

const toEntries = (rows: Record<string, unknown>[]): Entry[] =>
  rows.map((row) => Object.fromEntries(Object.entries(row).map(([k, v]) => [k, typeof v === "boolean" ? v : v == null ? "" : String(v)])));

function fromEntries(rows: Entry[], numeric: string[] = []) {
  return rows.map((row) => Object.fromEntries(Object.entries(row).map(([k, v]) => {
    if (typeof v === "boolean") return [k, v];
    const s = v.trim();
    if (!s) return [k, null];
    return [k, numeric.includes(k) ? Number(s) : s];
  })));
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="border-t border-line pt-8">
      <h2 className="mb-5 text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

export function ProfileBuilder({ initial }: { initial: CandidateProfile }) {
  const t = useTranslations("profile");
  const tj = useTranslations("jobEnums");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const to = useTranslations("onboarding");
  const locale = useLocale();
  const [profile, setProfile] = useState(initial);
  const [draft, setDraft] = useState<Draft>(() => Object.fromEntries(TEXT_FIELDS.map((f) => [f, profile[f] == null ? "" : String(profile[f])])));
  const [experience, setExperience] = useState(() => toEntries(profile.experience));
  const [education, setEducation] = useState(() => toEntries(profile.education));
  const [certifications, setCertifications] = useState(() => toEntries(profile.certifications));
  const [projects, setProjects] = useState(() => toEntries(profile.projects ?? []));
  const [skills, setSkills] = useState(profile.skills);
  const [titles, setTitles] = useState(profile.preferred_titles);
  const [industries, setIndustries] = useState(profile.preferred_industries);
  const [countries, setCountries] = useState(profile.preferred_countries);
  const [employment, setEmployment] = useState(profile.employment_types);
  const [workplace, setWorkplace] = useState(profile.workplace_types);
  const [state, setState] = useState<{ busy: boolean; ok: boolean; errors: string[] }>({ busy: false, ok: false, errors: [] });

  const bind = (name: (typeof TEXT_FIELDS)[number]) => ({ value: draft[name], onChange: (e: { target: { value: string } }) => setDraft((d) => ({ ...d, [name]: e.target.value })) });
  const toggle = (list: string[], set: (v: string[]) => void, value: string) => set(list.includes(value) ? list.filter((v) => v !== value) : [...list, value]);

  async function save() {
    setState({ busy: true, ok: false, errors: [] });
    const payload: Record<string, unknown> = Object.fromEntries(TEXT_FIELDS.map((f) => {
      const v = draft[f].trim();
      return [f, v === "" ? null : NUMBER_FIELDS.has(f) ? Number(v) : v];
    }));
    Object.assign(payload, {
      experience: fromEntries(experience), education: fromEntries(education, ["start_year", "end_year"]),
      certifications: fromEntries(certifications, ["year"]), projects: fromEntries(projects), skills, preferred_titles: titles,
      preferred_industries: industries, preferred_countries: countries, employment_types: employment, workplace_types: workplace,
    });
    try {
      const updated = await apiFetch<CandidateProfile>("/candidate/profile", { method: "PUT", json: payload });
      setProfile(updated);
      setState({ busy: false, ok: true, errors: [] });
    } catch (err) {
      const errors = err instanceof ApiError && err.code === "validation"
        ? Object.entries(err.fields).map(([field, msg]) => `${field.replace(/\./g, " › ")}: ${msg}`)
        : [err instanceof ApiError && err.code === "network" ? te("network") : te("generic")];
      setState({ busy: false, ok: false, errors });
    }
  }

  const check = "flex items-center gap-2 rounded-full px-3 py-1.5 text-sm ring-1 ring-line has-[:checked]:bg-electric/10 has-[:checked]:ring-electric";

  return (
    <div className="space-y-8 pb-28">
      <div className="flex flex-wrap items-center justify-between gap-6">
        <div className="flex items-center gap-5">
          {profile.photo_url ? (
            // eslint-disable-next-line @next/next/no-img-element -- resized WebP from our media endpoint
            <img src={profile.photo_url} alt={t("photo")} className="size-20 rounded-full object-cover ring-1 ring-line" />
          ) : (
            <span className="grid size-20 place-items-center rounded-full bg-navy text-2xl font-semibold text-white" aria-hidden>{profile.full_name.charAt(0)}</span>
          )}
          <ImageUpload<CandidateProfile> endpoint="/candidate/profile/photo" label={t("uploadPhoto")} hint={t("photoHint")} onUploaded={setProfile} />
        </div>
        <div>
          <CompletionRing percent={profile.completion_percent} label={t("completion", { percent: profile.completion_percent })} />
          <p className="mt-1 text-xs text-subtle">{t("completionHint")}</p>
        </div>
      </div>

      <Section title={t("basics")}>
        <div className="grid gap-5 sm:grid-cols-2">
          <div className="sm:col-span-2"><Field label={t("headline")} hint={t("headlineHint")}>{(id, d) => <Input id={id} aria-describedby={d} maxLength={200} {...bind("headline")} />}</Field></div>
          <Field label={t("currentTitle")}>{(id) => <Input id={id} maxLength={160} {...bind("current_title")} />}</Field>
          <Field label={t("yearsExperience")}>{(id) => <Input id={id} inputMode="numeric" {...bind("years_experience")} />}</Field>
          <Field label={t("phone")}>{(id) => <Input id={id} type="tel" autoComplete="tel" {...bind("phone")} />}</Field>
          <Field label={to("country")}>{(id) => <CountrySelect id={id} {...bind("country")} />}</Field>
          <Field label={to("city")}>{(id) => <Input id={id} autoComplete="address-level2" {...bind("city")} />}</Field>
          <div className="sm:col-span-2"><Field label={t("summary")}>{(id) => <Textarea id={id} rows={4} maxLength={3000} {...bind("summary")} />}</Field></div>
        </div>
      </Section>

      <Section title={t("skills")}><TagInput label={t("skills")} hint={t("skillsHint")} values={skills} onChange={setSkills} /></Section>
      <Section title={t("experience")}><EntryList kind="experience" entries={experience} onChange={setExperience} /></Section>
      <Section title={t("education")}><EntryList kind="education" entries={education} onChange={setEducation} /></Section>
      <Section title={t("certifications")}><EntryList kind="certifications" entries={certifications} onChange={setCertifications} /></Section>
      <Section title={t("projects")}><EntryList kind="projects" entries={projects} onChange={setProjects} /></Section>

      <Section title={t("links")}>
        <div className="grid gap-5 sm:grid-cols-3">
          <Field label={t("portfolio")}>{(id) => <Input id={id} type="url" placeholder="https://" {...bind("portfolio_url")} />}</Field>
          <Field label={t("linkedin")}>{(id) => <Input id={id} type="url" placeholder="https://www.linkedin.com/in/" {...bind("linkedin_url")} />}</Field>
          <Field label={t("github")}>{(id) => <Input id={id} type="url" placeholder="https://github.com/" {...bind("github_url")} />}</Field>
        </div>
      </Section>

      <Section title={t("preferences")}>
        <div className="grid gap-6">
          <TagInput label={t("preferredTitles")} values={titles} onChange={setTitles} max={10} />
          <TagInput label={t("preferredIndustries")} values={industries} onChange={setIndustries} max={10} />
          <TagInput label={t("preferredCountries")} hint={t("countriesHint")} values={countries} onChange={setCountries} max={20} transform={(v) => v.toUpperCase().slice(0, 2)} />
          <div className="grid gap-5 sm:grid-cols-3">
            <Field label={t("salaryMin")}>{(id) => <Input id={id} inputMode="numeric" {...bind("preferred_salary_min")} />}</Field>
            <Field label={t("currency")}>{(id) => (
              <Select id={id} {...bind("preferred_salary_currency")}>
                <option value="">{t("notSet")}</option>
                {CURRENCY_CODES.map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
            )}</Field>
            <Field label={t("period")}>{(id) => (
              <Select id={id} {...bind("preferred_salary_period")}>
                <option value="">{t("notSet")}</option>
                {(["year", "month", "hour"] as const).map((p) => <option key={p} value={p}>{tj(`period.${p}`)}</option>)}
              </Select>
            )}</Field>
          </div>
          <fieldset>
            <legend className="mb-2 text-sm font-medium">{t("employmentTypes")}</legend>
            <div className="flex flex-wrap gap-2">
              {(["full_time", "part_time", "contract", "internship", "temporary"] as const).map((v) => (
                <label key={v} className={check}><input type="checkbox" className="sr-only" checked={employment.includes(v)} onChange={() => toggle(employment, setEmployment, v)} />{tj(`employment.${v}`)}</label>
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend className="mb-2 text-sm font-medium">{t("workplaceTypes")}</legend>
            <div className="flex flex-wrap gap-2">
              {(["onsite", "hybrid", "remote"] as const).map((v) => (
                <label key={v} className={check}><input type="checkbox" className="sr-only" checked={workplace.includes(v)} onChange={() => toggle(workplace, setWorkplace, v)} />{tj(`workplace.${v}`)}</label>
              ))}
            </div>
          </fieldset>
          <Field label={t("availability")}>{(id) => (
            <Select id={id} className="sm:max-w-xs" {...bind("availability")}>
              <option value="">{t("notSet")}</option>
              {(["immediately", "2_weeks", "1_month", "3_months", "not_looking"] as const).map((a) => <option key={a} value={a}>{t(`availabilityOptions.${a}`)}</option>)}
            </Select>
          )}</Field>
        </div>
      </Section>

      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-white/95 backdrop-blur" lang={locale}>
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="min-w-0 flex-1 text-sm" aria-live="polite">
            {state.ok && <span className="font-medium text-success">{tc("saved")}</span>}
            {state.errors.length > 0 && <Alert>{state.errors.map((e) => <div key={e}>{e}</div>)}</Alert>}
          </div>
          <Button type="button" size="lg" loading={state.busy} onClick={save}>{t("saveBar")}</Button>
        </div>
      </div>
    </div>
  );
}

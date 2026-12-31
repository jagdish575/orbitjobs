"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { CountrySelect } from "@/components/forms/country-select";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { useRouter } from "@/i18n/navigation";
import { ApiError, apiFetch } from "@/lib/api";
import { CURRENCY_CODES } from "@/lib/countries";
import type { EmployerJob } from "@/lib/employer";
import type { Category } from "@/lib/types";

const WORKPLACE = ["onsite", "hybrid", "remote"] as const;
const EMPLOYMENT = ["full_time", "part_time", "contract", "internship", "temporary"] as const;
const PERIODS = ["year", "month", "hour"] as const;
const DURATIONS = [7, 14, 30, 60, 90];

type Values = {
  title: string; description: string; location_text: string; country: string; city: string;
  workplace_type: string; employment_type: string; experience_min: string; experience_max: string;
  salary_min: string; salary_max: string; salary_currency: string; salary_period: string;
  application_url: string; category: string; expires_in_days: string;
};

const s = (v: string | number | null | undefined) => (v === null || v === undefined ? "" : String(v));

function initial(job?: EmployerJob): Values {
  return {
    title: s(job?.title), description: s(job?.description), location_text: s(job?.location_text), country: s(job?.country), city: s(job?.city),
    workplace_type: s(job?.workplace_type), employment_type: s(job?.employment_type), experience_min: s(job?.experience_min), experience_max: s(job?.experience_max),
    salary_min: s(job?.salary_min), salary_max: s(job?.salary_max), salary_currency: s(job?.salary_currency), salary_period: s(job?.salary_period),
    application_url: s(job?.application_url), category: s(job?.category), expires_in_days: "60",
  };
}

const num = (v: string) => (v.trim() === "" ? null : Number(v));
const isUrl = (v: string) => {
  try {
    const u = new URL(v.trim());
    return (u.protocol === "https:" || u.protocol === "http:") && !!u.hostname;
  } catch {
    return false;
  }
};

/** Validates in the browser with the same rules as the server; the server has the last word. */
function validate(v: Values): Partial<Record<keyof Values, string>> {
  const e: Partial<Record<keyof Values, string>> = {};
  if (v.title.trim().length < 3) e.title = "errTitle";
  if (v.description.trim().length < 120) e.description = "errDescription";
  if (!isUrl(v.application_url)) e.application_url = "errUrl";
  if (!v.workplace_type) e.workplace_type = "choose";
  if (!v.employment_type) e.employment_type = "choose";
  if (!v.location_text.trim() && !v.country && v.workplace_type !== "remote") e.location_text = "errLocation";
  const [emin, emax, smin, smax] = [num(v.experience_min), num(v.experience_max), num(v.salary_min), num(v.salary_max)];
  if (emin !== null && emax !== null && emin > emax) e.experience_max = "errRange";
  if (smin !== null && smax !== null && smin > smax) e.salary_max = "errRange";
  if ((smin !== null || smax !== null) && !(v.salary_currency && v.salary_period)) e.salary_currency = "errSalary";
  return e;
}

export function JobForm({ job, categories }: { job?: EmployerJob; categories: Category[] }) {
  const t = useTranslations("employerArea");
  const tj = useTranslations("jobEnums");
  const tcat = useTranslations("categories");
  const te = useTranslations("errors");
  const router = useRouter();
  const [values, setValues] = useState<Values>(() => initial(job));
  const [errors, setErrors] = useState<Partial<Record<keyof Values, string>>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof Values) => (e: { target: { value: string } }) => setValues((v) => ({ ...v, [key]: e.target.value }));
  const err = (key: keyof Values) => (errors[key] ? (errors[key] === "choose" ? t("choose") : t(errors[key] as "errTitle")) : undefined);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validate(values);
    setErrors(found);
    if (Object.keys(found).length) return;
    const body = {
      title: values.title.trim(),
      description: values.description.trim(),
      location_text: values.location_text.trim() || null,
      country: values.country || null,
      city: values.city.trim() || null,
      workplace_type: values.workplace_type,
      employment_type: values.employment_type,
      experience_min: num(values.experience_min),
      experience_max: num(values.experience_max),
      salary_min: num(values.salary_min),
      salary_max: num(values.salary_max),
      salary_currency: values.salary_currency || null,
      salary_period: values.salary_period || null,
      application_url: values.application_url.trim(),
      category: values.category || null,
      expires_in_days: Number(values.expires_in_days),
    };
    setBusy(true);
    setFormError(null);
    try {
      const saved = await apiFetch<EmployerJob>(job ? `/employer/jobs/${job.id}` : "/employer/jobs", { method: job ? "PUT" : "POST", json: body });
      router.push(`/employer/jobs/${saved.id}?saved=1`);
      router.refresh();
    } catch (error) {
      if (error instanceof ApiError && error.code === "company_rejected") setFormError(t("errRejected"));
      else if (error instanceof ApiError && error.code === "validation") setFormError(Object.values(error.fields)[0] ?? te("generic"));
      else if (error instanceof ApiError && error.status === 429) setFormError(te("rateLimited"));
      else setFormError(error instanceof ApiError && error.message ? error.message : te("generic"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      {formError && <Alert>{formError}</Alert>}
      <Field label={t("fieldTitle")} error={err("title")}>
        {(id, d) => <Input id={id} aria-describedby={d} aria-invalid={!!errors.title} maxLength={200} value={values.title} onChange={set("title")} />}
      </Field>
      <Field label={t("fieldDescription")} hint={t("descriptionHint")} error={err("description")}>
        {(id, d) => <Textarea id={id} aria-describedby={d} aria-invalid={!!errors.description} className="min-h-56" maxLength={20000} value={values.description} onChange={set("description")} />}
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("fieldWorkplace")} error={err("workplace_type")}>
          {(id, d) => (
            <Select id={id} aria-describedby={d} aria-invalid={!!errors.workplace_type} value={values.workplace_type} onChange={set("workplace_type")}>
              <option value="">{t("choose")}</option>
              {WORKPLACE.map((w) => <option key={w} value={w}>{tj(`workplace.${w}`)}</option>)}
            </Select>
          )}
        </Field>
        <Field label={t("fieldEmployment")} error={err("employment_type")}>
          {(id, d) => (
            <Select id={id} aria-describedby={d} aria-invalid={!!errors.employment_type} value={values.employment_type} onChange={set("employment_type")}>
              <option value="">{t("choose")}</option>
              {EMPLOYMENT.map((w) => <option key={w} value={w}>{tj(`employment.${w}`)}</option>)}
            </Select>
          )}
        </Field>
      </div>
      <Field label={t("fieldLocation")} hint={t("locationHint")} error={err("location_text")}>
        {(id, d) => <Input id={id} aria-describedby={d} aria-invalid={!!errors.location_text} maxLength={200} value={values.location_text} onChange={set("location_text")} />}
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("fieldCountry")}>{(id) => <CountrySelect id={id} value={values.country} onChange={set("country")} />}</Field>
        <Field label={t("fieldCity")}>{(id) => <Input id={id} maxLength={120} value={values.city} onChange={set("city")} />}</Field>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("fieldExpMin")}>{(id) => <Input id={id} type="number" min={0} max={60} inputMode="numeric" value={values.experience_min} onChange={set("experience_min")} />}</Field>
        <Field label={t("fieldExpMax")} error={err("experience_max")}>
          {(id, d) => <Input id={id} aria-describedby={d} aria-invalid={!!errors.experience_max} type="number" min={0} max={60} inputMode="numeric" value={values.experience_max} onChange={set("experience_max")} />}
        </Field>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("fieldSalaryMin")} hint={t("salaryHint")}>{(id, d) => <Input id={id} aria-describedby={d} type="number" min={0} inputMode="numeric" value={values.salary_min} onChange={set("salary_min")} />}</Field>
          <Field label={t("fieldSalaryMax")} error={err("salary_max")}>
            {(id, d) => <Input id={id} aria-describedby={d} aria-invalid={!!errors.salary_max} type="number" min={0} inputMode="numeric" value={values.salary_max} onChange={set("salary_max")} />}
          </Field>
          <Field label={t("fieldCurrency")} error={err("salary_currency")}>
            {(id, d) => (
              <Select id={id} aria-describedby={d} aria-invalid={!!errors.salary_currency} value={values.salary_currency} onChange={set("salary_currency")}>
                <option value="">{t("choose")}</option>
                {CURRENCY_CODES.map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
            )}
          </Field>
          <Field label={t("fieldPeriod")}>
            {(id) => (
              <Select id={id} value={values.salary_period} onChange={set("salary_period")}>
                <option value="">{t("choose")}</option>
                {PERIODS.map((p) => <option key={p} value={p}>{tj(`period.${p}`)}</option>)}
              </Select>
            )}
          </Field>
      </div>
      <Field label={t("fieldApplyUrl")} hint={t("applyUrlHint")} error={err("application_url")}>
        {(id, d) => <Input id={id} aria-describedby={d} aria-invalid={!!errors.application_url} type="url" inputMode="url" maxLength={2000} value={values.application_url} onChange={set("application_url")} />}
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("fieldCategory")}>
          {(id) => (
            <Select id={id} value={values.category} onChange={set("category")}>
              <option value="">{t("categoryAuto")}</option>
              {categories.map((c) => <option key={c.slug} value={c.slug}>{tcat.has(c.name_key) ? tcat(c.name_key) : c.slug}</option>)}
            </Select>
          )}
        </Field>
        <Field label={t("fieldExpires")}>
          {(id) => (
            <Select id={id} value={values.expires_in_days} onChange={set("expires_in_days")}>
              {DURATIONS.map((d) => <option key={d} value={d}>{t("days", { count: d })}</option>)}
            </Select>
          )}
        </Field>
      </div>
      <Button type="submit" size="lg" loading={busy}>{job ? t("saveJob") : t("publish")}</Button>
    </form>
  );
}

export function CloseJob({ id }: { id: string }) {
  const t = useTranslations("employerArea");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const router = useRouter();
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function close() {
    setBusy(true);
    setError(null);
    try {
      await apiFetch(`/employer/jobs/${id}/close`, { method: "POST" });
      setConfirming(false);
      router.refresh();
    } catch {
      setError(te("generic"));
    } finally {
      setBusy(false);
    }
  }

  if (!confirming) return <Button type="button" variant="secondary" onClick={() => setConfirming(true)}>{t("close")}</Button>;
  return (
    <div role="group" aria-label={t("close")} className="space-y-3 rounded-md bg-danger/5 p-4 ring-1 ring-danger/20">
      {error && <Alert>{error}</Alert>}
      <p className="text-sm">{t("closeConfirm")}</p>
      <div className="flex gap-2">
        <Button type="button" variant="danger" size="sm" loading={busy} onClick={close}>{t("closeYes")}</Button>
        <Button type="button" variant="ghost" size="sm" onClick={() => setConfirming(false)}>{tc("cancel")}</Button>
      </div>
    </div>
  );
}

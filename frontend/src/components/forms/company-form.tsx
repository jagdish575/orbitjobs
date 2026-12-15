"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Field, Input, Textarea } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { useRouter } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";
import { blankToNull, companySchema, type CompanyValues } from "@/lib/schemas";
export { toCompanyValues, type EmployerProfile } from "@/lib/company";
import { CountrySelect } from "./country-select";
import { useApiErrors, useFieldError } from "./use-api-form";

export function CompanyForm({ initial, redirectTo }: { initial: CompanyValues; redirectTo?: string }) {
  const t = useTranslations("onboarding");
  const tc = useTranslations("common");
  const router = useRouter();
  const fieldError = useFieldError();
  const [saved, setSaved] = useState(false);
  const form = useForm<CompanyValues>({ resolver: zodResolver(companySchema), defaultValues: initial });
  const { formError, handle } = useApiErrors(form.setError);
  const { errors, isSubmitting } = form.formState;

  async function onSubmit(values: CompanyValues) {
    setSaved(false);
    try {
      await apiFetch("/employer/profile", { method: "PUT", json: blankToNull(values) });
      if (redirectTo) router.push(redirectTo);
      else setSaved(true);
      router.refresh();
    } catch (error) {
      handle(error);
    }
  }

  const err = (name: keyof CompanyValues) => fieldError(errors[name]?.message);
  return (
    <form onSubmit={form.handleSubmit(onSubmit)} noValidate className="space-y-5">
      {formError && <Alert>{formError}</Alert>}
      {saved && <Alert tone="success">{tc("saved")}</Alert>}
      <Field label={t("companyName")} error={err("company_name")}>
        {(id, d) => <Input id={id} aria-describedby={d} autoComplete="organization" {...form.register("company_name")} />}
      </Field>
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label={t("companyEmail")} hint={t("companyEmailHint")} error={err("company_email")}>
          {(id, d) => <Input id={id} aria-describedby={d} type="email" autoComplete="email" {...form.register("company_email")} />}
        </Field>
        <Field label={t("companyWebsite")} optional={tc("optional")} error={err("company_website")}>
          {(id, d) => <Input id={id} aria-describedby={d} type="url" inputMode="url" placeholder="https://" {...form.register("company_website")} />}
        </Field>
        <Field label={t("industry")} optional={tc("optional")} error={err("industry")}>
          {(id, d) => <Input id={id} aria-describedby={d} {...form.register("industry")} />}
        </Field>
        <Field label={t("country")} optional={tc("optional")} error={err("country")}>
          {(id, d) => <CountrySelect id={id} aria-describedby={d} autoComplete="country" {...form.register("country")} />}
        </Field>
        <Field label={t("city")} optional={tc("optional")} error={err("city")}>
          {(id, d) => <Input id={id} aria-describedby={d} autoComplete="address-level2" {...form.register("city")} />}
        </Field>
        <Field label={t("recruiterName")} error={err("recruiter_name")}>
          {(id, d) => <Input id={id} aria-describedby={d} autoComplete="name" {...form.register("recruiter_name")} />}
        </Field>
        <Field label={t("recruiterTitle")} optional={tc("optional")} error={err("recruiter_title")}>
          {(id, d) => <Input id={id} aria-describedby={d} autoComplete="organization-title" {...form.register("recruiter_title")} />}
        </Field>
      </div>
      <Field label={t("description")} optional={tc("optional")} error={err("description")}>
        {(id, d) => <Textarea id={id} aria-describedby={d} rows={5} {...form.register("description")} />}
      </Field>
      <Button type="submit" size="lg" loading={isSubmitting}>{redirectTo ? t("saveCompany") : tc("save")}</Button>
    </form>
  );
}

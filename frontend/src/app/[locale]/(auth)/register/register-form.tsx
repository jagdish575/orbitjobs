"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { MailCheck } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { PasswordInput } from "@/components/forms/password-input";
import { RoleChoice, type RoleName } from "@/components/forms/role-choice";
import { useApiErrors, useFieldError } from "@/components/forms/use-api-form";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";
import { registerSchema, type RegisterValues } from "@/lib/schemas";

export function RegisterForm({ initialRole }: { initialRole: RoleName | null }) {
  const t = useTranslations("auth");
  const locale = useLocale();
  const fieldError = useFieldError();
  const [role, setRole] = useState<RoleName | null>(initialRole);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const form = useForm<RegisterValues>({ resolver: zodResolver(registerSchema), defaultValues: { full_name: "", email: "", password: "" } });
  const { formError, handle } = useApiErrors(form.setError);
  const { errors, isSubmitting } = form.formState;

  if (!role) return <RoleChoice onChoose={setRole} />;

  if (sentTo) {
    return (
      <div role="status">
        <MailCheck className="size-8 text-electric" aria-hidden />
        <h1 className="mt-4 text-2xl font-semibold tracking-[-0.02em]">{t("checkInboxTitle")}</h1>
        <p className="mt-2 text-muted">{t("checkInboxBody", { email: sentTo })}</p>
      </div>
    );
  }

  async function onSubmit(values: RegisterValues) {
    try {
      await apiFetch("/auth/register", { json: { email: values.email, password: values.password, full_name: values.full_name, role, locale } });
      setSentTo(values.email);
    } catch (error) {
      handle(error);
    }
  }

  return (
    <form onSubmit={form.handleSubmit(onSubmit)} noValidate className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-[-0.02em]">{t("registerTitle")}</h1>
        <p className="mt-1.5 text-sm text-muted">
          {t("registerAs", { role: role === "candidate" ? t("roleCandidate") : t("roleEmployer") })}{" "}
          <button type="button" onClick={() => setRole(null)} className="font-medium text-electric hover:underline">{t("changeRole")}</button>
        </p>
      </div>
      {formError && <Alert>{formError}</Alert>}
      <Field label={t("fullName")} error={fieldError(errors.full_name?.message)}>
        {(id, d) => <Input id={id} aria-describedby={d} autoComplete="name" aria-invalid={!!errors.full_name} {...form.register("full_name")} />}
      </Field>
      <Field label={role === "employer" ? t("workEmail") : t("email")} error={fieldError(errors.email?.message)}>
        {(id, d) => <Input id={id} aria-describedby={d} type="email" autoComplete="email" aria-invalid={!!errors.email} {...form.register("email")} />}
      </Field>
      <Field label={t("password")} hint={t("passwordHint")} error={fieldError(errors.password?.message)}>
        {(id, d) => <PasswordInput id={id} aria-describedby={d} autoComplete="new-password" toggleLabel={t("showPassword")} aria-invalid={!!errors.password} {...form.register("password")} />}
      </Field>
      <div>
        <label className="flex items-start gap-2.5 text-sm text-muted">
          <input type="checkbox" className="mt-0.5 size-4 accent-electric" {...form.register("accept")} />
          <span>
            {t.rich("accept", {
              terms: (chunks) => <Link href="/terms" className="text-electric underline-offset-2 hover:underline" target="_blank">{chunks}</Link>,
              privacy: (chunks) => <Link href="/privacy-policy" className="text-electric underline-offset-2 hover:underline" target="_blank">{chunks}</Link>,
            })}
          </span>
        </label>
        {errors.accept && <p className="mt-1 text-sm text-danger">{fieldError(errors.accept.message)}</p>}
      </div>
      <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>{t("createAccount")}</Button>
      <p className="text-center text-sm text-muted">
        {t("haveAccount")} <Link href="/login" className="font-medium text-electric hover:underline">{t("signIn")}</Link>
      </p>
    </form>
  );
}

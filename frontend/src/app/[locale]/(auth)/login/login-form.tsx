"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useForm } from "react-hook-form";
import { PasswordInput } from "@/components/forms/password-input";
import { useApiErrors, useFieldError } from "@/components/forms/use-api-form";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { Link, useRouter } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";
import { homeFor, safeNext } from "@/lib/auth";
import { loginSchema, type LoginValues } from "@/lib/schemas";
import type { Me } from "@/lib/types";

export function LoginForm({ next }: { next: string | null }) {
  const t = useTranslations("auth");
  const router = useRouter();
  const fieldError = useFieldError();
  const form = useForm<LoginValues>({ resolver: zodResolver(loginSchema), defaultValues: { email: "", password: "" } });
  const { formError, handle } = useApiErrors(form.setError);
  const { errors, isSubmitting } = form.formState;

  async function onSubmit(values: LoginValues) {
    try {
      await apiFetch("/auth/login", { json: values });
      const me = await apiFetch<Me>("/me");
      router.replace(safeNext(next) ?? homeFor(me), { locale: me.preferred_locale });
      router.refresh();
    } catch (error) {
      handle(error, { invalid_credentials: t("invalidCredentials"), too_many_attempts: t("tooManyAttempts"), account_suspended: t("suspended") });
    }
  }

  return (
    <form onSubmit={form.handleSubmit(onSubmit)} noValidate className="space-y-5">
      <h1 className="text-2xl font-semibold tracking-[-0.02em]">{t("loginTitle")}</h1>
      {formError && <Alert>{formError}</Alert>}
      <Field label={t("email")} error={fieldError(errors.email?.message)}>
        {(id, d) => <Input id={id} aria-describedby={d} type="email" autoComplete="email" aria-invalid={!!errors.email} {...form.register("email")} />}
      </Field>
      <Field label={t("password")} error={fieldError(errors.password?.message)}>
        {(id, d) => <PasswordInput id={id} aria-describedby={d} autoComplete="current-password" toggleLabel={t("showPassword")} aria-invalid={!!errors.password} {...form.register("password")} />}
      </Field>
      <div className="flex justify-end">
        <Link href="/forgot-password" className="text-sm font-medium text-electric hover:underline">{t("forgot")}</Link>
      </div>
      <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>{t("signIn")}</Button>
      <p className="text-center text-sm text-muted">
        {t("noAccount")} <Link href="/register" className="font-medium text-electric hover:underline">{t("createAccount")}</Link>
      </p>
    </form>
  );
}

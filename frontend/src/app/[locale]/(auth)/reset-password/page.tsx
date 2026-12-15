"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { PasswordInput } from "@/components/forms/password-input";
import { useApiErrors, useFieldError } from "@/components/forms/use-api-form";
import { Button, buttonClass } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";
import { resetSchema } from "@/lib/schemas";

function ResetForm() {
  const t = useTranslations("auth");
  const token = useSearchParams().get("token");
  const fieldError = useFieldError();
  const [done, setDone] = useState(false);
  const form = useForm<z.infer<typeof resetSchema>>({ resolver: zodResolver(resetSchema), defaultValues: { password: "", confirm: "" } });
  const { formError, handle } = useApiErrors(form.setError);
  const { errors } = form.formState;

  if (!token) {
    return (
      <div className="space-y-5">
        <Alert>{t("linkInvalid")}</Alert>
        <Link href="/forgot-password" className={buttonClass("primary", "lg", "w-full")}>{t("requestNewLink")}</Link>
      </div>
    );
  }
  if (done) {
    return (
      <div className="space-y-5">
        <Alert tone="success">{t("resetDone")}</Alert>
        <Link href="/login" className={buttonClass("primary", "lg", "w-full")}>{t("signIn")}</Link>
      </div>
    );
  }

  async function onSubmit({ password }: z.infer<typeof resetSchema>) {
    try {
      await apiFetch("/auth/reset-password", { json: { token, password } });
      setDone(true);
    } catch (error) {
      handle(error, { invalid_token: t("linkInvalid") });
    }
  }

  return (
    <form onSubmit={form.handleSubmit(onSubmit)} noValidate className="space-y-5">
      {formError && (
        <Alert>
          {formError} <Link href="/forgot-password" className="font-medium underline">{t("requestNewLink")}</Link>
        </Alert>
      )}
      <Field label={t("newPassword")} hint={t("passwordHint")} error={fieldError(errors.password?.message)}>
        {(id, d) => <PasswordInput id={id} aria-describedby={d} autoComplete="new-password" toggleLabel={t("newPassword")} {...form.register("password")} />}
      </Field>
      <Field label={t("confirmPassword")} error={fieldError(errors.confirm?.message)}>
        {(id, d) => <PasswordInput id={id} aria-describedby={d} autoComplete="new-password" toggleLabel={t("confirmPassword")} {...form.register("confirm")} />}
      </Field>
      <Button type="submit" size="lg" className="w-full" loading={form.formState.isSubmitting}>{t("resetButton")}</Button>
    </form>
  );
}

export default function ResetPasswordPage() {
  const t = useTranslations("auth");
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold tracking-[-0.02em]">{t("resetTitle")}</h1>
      <Suspense><ResetForm /></Suspense>
    </div>
  );
}

"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { useApiErrors, useFieldError } from "@/components/forms/use-api-form";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";
import { forgotSchema } from "@/lib/schemas";

export default function ForgotPasswordPage() {
  const t = useTranslations("auth");
  const fieldError = useFieldError();
  const [sentTo, setSentTo] = useState<string | null>(null);
  const form = useForm<z.infer<typeof forgotSchema>>({ resolver: zodResolver(forgotSchema), defaultValues: { email: "" } });
  const { formError, handle } = useApiErrors(form.setError);

  async function onSubmit({ email }: z.infer<typeof forgotSchema>) {
    try {
      await apiFetch("/auth/forgot-password", { json: { email } });
      setSentTo(email);
    } catch (error) {
      handle(error);
    }
  }

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold tracking-[-0.02em]">{t("forgotTitle")}</h1>
      {sentTo ? (
        <Alert tone="success">{t("forgotSent", { email: sentTo })}</Alert>
      ) : (
        <form onSubmit={form.handleSubmit(onSubmit)} noValidate className="space-y-5">
          <p className="text-muted">{t("forgotBody")}</p>
          {formError && <Alert>{formError}</Alert>}
          <Field label={t("email")} error={fieldError(form.formState.errors.email?.message)}>
            {(id, d) => <Input id={id} aria-describedby={d} type="email" autoComplete="email" {...form.register("email")} />}
          </Field>
          <Button type="submit" size="lg" className="w-full" loading={form.formState.isSubmitting}>{t("sendLink")}</Button>
        </form>
      )}
      <p className="text-center text-sm"><Link href="/login" className="font-medium text-electric hover:underline">{t("signIn")}</Link></p>
    </div>
  );
}

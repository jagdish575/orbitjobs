"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useApiErrors, useFieldError } from "@/components/forms/use-api-form";
import { Button } from "@/components/ui/button";
import { Field, Input, Textarea } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { apiFetch } from "@/lib/api";
import { emailField } from "@/lib/schemas";

const schema = z.object({
  name: z.string().trim().min(1, "required").max(160, "tooLong"),
  email: emailField,
  subject: z.string().trim().min(1, "required").max(200, "tooLong"),
  message: z.string().trim().min(1, "required").max(5000, "tooLong"),
  website: z.string().optional(),
});
type Values = z.infer<typeof schema>;

export function ContactForm() {
  const t = useTranslations("pages");
  const ta = useTranslations("auth");
  const fieldError = useFieldError();
  const [sent, setSent] = useState(false);
  const form = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { name: "", email: "", subject: "", message: "", website: "" } });
  const { formError, handle } = useApiErrors(form.setError);
  const { errors, isSubmitting } = form.formState;

  if (sent) return <Alert tone="success">{t("sent")}</Alert>;

  return (
    <form
      noValidate
      className="space-y-5"
      onSubmit={form.handleSubmit(async (values) => {
        try {
          await apiFetch("/contact", { json: values });
          setSent(true);
        } catch (error) {
          handle(error);
        }
      })}
    >
      {formError && <Alert>{formError}</Alert>}
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label={t("name")} error={fieldError(errors.name?.message)}>{(id) => <Input id={id} autoComplete="name" {...form.register("name")} />}</Field>
        <Field label={ta("email")} error={fieldError(errors.email?.message)}>{(id) => <Input id={id} type="email" autoComplete="email" {...form.register("email")} />}</Field>
      </div>
      <Field label={t("subject")} error={fieldError(errors.subject?.message)}>{(id) => <Input id={id} {...form.register("subject")} />}</Field>
      <Field label={t("message")} error={fieldError(errors.message?.message)}>{(id) => <Textarea id={id} rows={7} {...form.register("message")} />}</Field>
      {/* Honeypot: hidden from people, filled by naive bots. */}
      <div aria-hidden className="absolute -start-[9999px] h-px w-px overflow-hidden">
        <label>Website<input tabIndex={-1} autoComplete="off" {...form.register("website")} /></label>
      </div>
      <Button type="submit" size="lg" loading={isSubmitting}>{t("send")}</Button>
    </form>
  );
}

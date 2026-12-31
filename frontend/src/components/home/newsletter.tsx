"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/field";
import { ApiError, apiFetch } from "@/lib/api";

const schema = z.object({ email: z.email() });

export function Newsletter() {
  const t = useTranslations("home");
  const te = useTranslations("errors");
  const locale = useLocale();
  const [state, setState] = useState<"idle" | "done">("idle");
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });

  async function onSubmit({ email }: z.infer<typeof schema>) {
    setError(null);
    try {
      await apiFetch("/newsletter", { json: { email, locale } });
      setState("done");
    } catch (err) {
      setError(err instanceof ApiError && err.status === 429 ? te("rateLimited") : err instanceof ApiError && err.code === "network" ? te("network") : te("generic"));
    }
  }

  return (
    <section className="rounded-[var(--radius-panel)] bg-mist px-6 py-10 sm:px-10" aria-labelledby="newsletter-title">
      <div className="grid grid-cols-1 gap-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] md:items-center">
        <div>
          <h2 id="newsletter-title" className="text-2xl font-semibold tracking-[-0.02em]">{t("newsletterTitle")}</h2>
          <p className="mt-2 text-muted">{t("newsletterBody")}</p>
        </div>
        {state === "done" ? (
          <p role="status" className="font-medium text-success">{t("newsletterDone")}</p>
        ) : (
          <form onSubmit={handleSubmit(onSubmit)} noValidate className="flex flex-col gap-2 sm:flex-row">
            <label className="flex-1">
              <span className="sr-only">{t("newsletterEmail")}</span>
              <Input type="email" autoComplete="email" placeholder={t("newsletterEmail")} aria-invalid={!!formState.errors.email} {...register("email")} />
            </label>
            <Button type="submit" loading={formState.isSubmitting}>{t("newsletterButton")}</Button>
            {error && <p role="alert" className="text-sm text-danger sm:basis-full">{error}</p>}
          </form>
        )}
      </div>
    </section>
  );
}

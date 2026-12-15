"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import type { FieldValues, Path, UseFormSetError } from "react-hook-form";
import { ApiError } from "@/lib/api";

/** Maps API failures onto form fields or a single form-level message. */
export function useApiErrors<T extends FieldValues>(setError: UseFormSetError<T>) {
  const te = useTranslations("errors");
  const tv = useTranslations("validation");
  const [formError, setFormError] = useState<string | null>(null);

  function handle(error: unknown, overrides: Record<string, string> = {}) {
    if (!(error instanceof ApiError)) return setFormError(te("generic"));
    if (overrides[error.code]) return setFormError(overrides[error.code]);
    if (error.code === "network") return setFormError(te("network"));
    if (error.status === 429) return setFormError(te("rateLimited"));
    if (error.code === "validation" && Object.keys(error.fields).length) {
      for (const [field, message] of Object.entries(error.fields)) {
        // The API's email messages are technical; show the friendly translated one instead.
        const friendly = /email/.test(field) && /email/i.test(message) ? tv("emailInvalid") : message;
        setError(field as Path<T>, { message: friendly });
      }
      return setFormError(null);
    }
    setFormError(error.message || te("generic"));
  }

  return { formError, setFormError, handle };
}

/** Translate a zod key like "passwordTooShort"; pass through server-provided sentences. */
export function useFieldError() {
  const t = useTranslations("validation");
  return (message?: string) => (message ? (t.has(message) ? t(message) : message) : undefined);
}

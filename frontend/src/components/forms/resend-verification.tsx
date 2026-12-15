"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ApiError, apiFetch } from "@/lib/api";

export function ResendVerification() {
  const t = useTranslations("auth");
  const te = useTranslations("errors");
  const [state, setState] = useState<"idle" | "busy" | "sent" | "error">("idle");
  const [message, setMessage] = useState("");

  async function resend() {
    setState("busy");
    try {
      await apiFetch("/auth/resend-verification", { method: "POST" });
      setState("sent");
    } catch (error) {
      setMessage(error instanceof ApiError && error.status === 429 ? te("rateLimited") : te("generic"));
      setState("error");
    }
  }

  if (state === "sent") return <p role="status" className="text-sm font-medium text-success">{t("resent")}</p>;
  return (
    <div className="space-y-2">
      <Button type="button" variant="secondary" onClick={resend} loading={state === "busy"}>{t("resend")}</Button>
      {state === "error" && <p role="alert" className="text-sm text-danger">{message}</p>}
    </div>
  );
}

"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { useRouter } from "@/i18n/navigation";
import { ApiError, apiFetch } from "@/lib/api";

export function DeleteAccount() {
  const t = useTranslations("settings");
  const te = useTranslations("errors");
  const tc = useTranslations("common");
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function remove() {
    setBusy(true);
    setError(null);
    try {
      await apiFetch("/me", { method: "DELETE", json: { password } });
      router.push("/");
      router.refresh();
    } catch (err) {
      setError(err instanceof ApiError && err.code === "wrong_password" ? t("wrongPassword") : te("generic"));
      setBusy(false);
    }
  }

  if (!open) return <Button type="button" variant="danger" onClick={() => setOpen(true)}>{t("deleteButton")}</Button>;

  return (
    <div className="space-y-4 rounded-[var(--radius-panel)] bg-danger/5 p-4 ring-1 ring-danger/20">
      <Field label={t("confirmPassword")} error={error ?? undefined}>
        {(id, d) => <Input id={id} aria-describedby={d} type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />}
      </Field>
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="danger" disabled={!password} loading={busy} onClick={remove}>{t("confirmDelete")}</Button>
        <Button type="button" variant="ghost" onClick={() => { setOpen(false); setPassword(""); }}>{tc("cancel")}</Button>
      </div>
    </div>
  );
}

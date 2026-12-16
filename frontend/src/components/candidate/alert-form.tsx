"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { ApiError, apiFetch } from "@/lib/api";
import { FREQUENCIES, type Frequency, type JobAlert } from "@/lib/candidate";

export function AlertForm({ query, onCreated }: { query: Record<string, string>; onCreated?: (alert: JobAlert) => void }) {
  const t = useTranslations("candidateArea");
  const te = useTranslations("errors");
  const [name, setName] = useState("");
  const [frequency, setFrequency] = useState<Frequency>("daily");
  const [minMatch, setMinMatch] = useState("");
  const [state, setState] = useState<{ busy: boolean; error: string | null; done: boolean }>({ busy: false, error: null, done: false });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) {
      setState({ busy: false, error: t("alertNameRequired"), done: false });
      return;
    }
    setState({ busy: true, error: null, done: false });
    try {
      const alert = await apiFetch<JobAlert>("/candidate/alerts", {
        method: "POST",
        json: { name: name.trim(), query, frequency, min_match: minMatch ? Number(minMatch) : null },
      });
      setState({ busy: false, error: null, done: true });
      onCreated?.(alert);
    } catch (err) {
      const error = err instanceof ApiError && err.code === "alert_limit" ? t("limitAlerts") : te("generic");
      setState({ busy: false, error, done: false });
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      <Field label={t("alertName")}>{(id) => <Input id={id} maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />}</Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("frequency")}>{(id) => (
          <Select id={id} value={frequency} onChange={(e) => setFrequency(e.target.value as Frequency)}>
            {FREQUENCIES.map((f) => <option key={f} value={f}>{t(`freq.${f}`)}</option>)}
          </Select>
        )}</Field>
        <Field label={t("minMatch")}>{(id) => <Input id={id} inputMode="numeric" value={minMatch} onChange={(e) => setMinMatch(e.target.value.replace(/\D/g, "").slice(0, 3))} />}</Field>
      </div>
      {state.error && <Alert>{state.error}</Alert>}
      {state.done && <p role="status" className="text-sm font-medium text-success">{t("alertCreated")}</p>}
      <Button type="submit" loading={state.busy}>{t("createAlert")}</Button>
    </form>
  );
}

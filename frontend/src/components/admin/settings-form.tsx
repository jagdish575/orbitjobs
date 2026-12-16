"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { useRouter } from "@/i18n/navigation";
import type { AgentConfig } from "@/lib/admin";
import { apiFetch } from "@/lib/api";

const schema = z.object({
  daily_target: z.coerce.number().int().min(1, "Between 1 and 5000.").max(5000, "Between 1 and 5000."),
  discovery_interval_minutes: z.coerce.number().int().min(15, "Between 15 and 1440.").max(1440, "Between 15 and 1440."),
  verify_interval_minutes: z.coerce.number().int().min(60, "Between 60 and 10080.").max(10080, "Between 60 and 10080."),
  ai_daily_token_budget: z.coerce.number().int().min(0, "Between 0 and 10,000,000.").max(10_000_000, "Between 0 and 10,000,000."),
});
type Values = z.infer<typeof schema>;

export function SettingsForm({ config }: { config: AgentConfig }) {
  const router = useRouter();
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.input<typeof schema>, unknown, Values>({ resolver: zodResolver(schema), defaultValues: config });
  const e = form.formState.errors;

  async function onSubmit(values: Values) {
    setSaved(false);
    setError(null);
    try {
      await apiFetch("/admin/agent", { method: "PATCH", json: values });
      setSaved(true);
      router.refresh();
    } catch {
      setError("Couldn't save the settings.");
    }
  }

  return (
    <form onSubmit={form.handleSubmit(onSubmit)} noValidate className="grid gap-4 sm:grid-cols-2">
      <Field label="Daily publish target" error={e.daily_target?.message}>{(id) => <Input id={id} inputMode="numeric" {...form.register("daily_target")} />}</Field>
      <Field label="Discovery every (minutes)" error={e.discovery_interval_minutes?.message}>{(id) => <Input id={id} inputMode="numeric" {...form.register("discovery_interval_minutes")} />}</Field>
      <Field label="Re-verify open jobs every (minutes)" error={e.verify_interval_minutes?.message}>{(id) => <Input id={id} inputMode="numeric" {...form.register("verify_interval_minutes")} />}</Field>
      <Field label="AI token budget per day" error={e.ai_daily_token_budget?.message}>{(id) => <Input id={id} inputMode="numeric" {...form.register("ai_daily_token_budget")} />}</Field>
      <div className="flex items-center gap-3 sm:col-span-2">
        <Button type="submit" size="sm" loading={form.formState.isSubmitting}>Save settings</Button>
        {saved && <span role="status" className="text-sm text-success">Saved</span>}
        {error && <span role="alert" className="text-sm text-danger">{error}</span>}
      </div>
    </form>
  );
}

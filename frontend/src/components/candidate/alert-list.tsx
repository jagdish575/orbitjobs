"use client";

import { Trash2 } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/field";
import { EmptyState } from "@/components/ui/misc";
import { apiFetch } from "@/lib/api";
import { FREQUENCIES, type Frequency, type JobAlert } from "@/lib/candidate";
import { formatDate } from "@/lib/format";

export function AlertList({ initial }: { initial: JobAlert[] }) {
  const t = useTranslations("candidateArea");
  const locale = useLocale();
  const [alerts, setAlerts] = useState(initial);

  async function setFrequency(alert: JobAlert, frequency: Frequency) {
    const updated = await apiFetch<JobAlert>(`/candidate/alerts/${alert.id}`, { method: "PATCH", json: { frequency } });
    setAlerts((all) => all.map((a) => (a.id === alert.id ? updated : a)));
  }

  async function remove(alert: JobAlert) {
    await apiFetch(`/candidate/alerts/${alert.id}`, { method: "DELETE" });
    setAlerts((all) => all.filter((a) => a.id !== alert.id));
  }

  if (alerts.length === 0) return <EmptyState title={t("alertsEmpty")} body={t("alertsIntro")} />;
  return (
    <ul className="divide-y divide-line rounded-[var(--radius-panel)] ring-1 ring-line">
      {alerts.map((a) => {
        const filters = Object.entries(a.query).map(([k, v]) => `${k}: ${v}`).join(" · ");
        return (
          <li key={a.id} className="flex flex-wrap items-center gap-3 p-4">
            <div className="min-w-0 flex-1">
              <p className="font-medium">{a.name}</p>
              <p className="text-xs text-subtle">{filters ? t("filtersSummary", { filters }) : t("noFilters")}</p>
              <p className="text-xs text-subtle">{a.last_run_at ? t("lastChecked", { date: formatDate(a.last_run_at, locale) }) : t("notRunYet")}</p>
            </div>
            <Select aria-label={`${t("frequency")}: ${a.name}`} value={a.frequency} onChange={(e) => setFrequency(a, e.target.value as Frequency)} className="w-auto">
              {FREQUENCIES.map((f) => <option key={f} value={f}>{t(`freq.${f}`)}</option>)}
            </Select>
            <Button type="button" variant="ghost" size="sm" aria-label={`${t("deleteAlert")}: ${a.name}`} onClick={() => remove(a)}>
              <Trash2 className="size-4" aria-hidden />
            </Button>
          </li>
        );
      })}
    </ul>
  );
}

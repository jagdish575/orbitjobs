"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Select, Textarea } from "@/components/ui/field";
import { Badge, EmptyState } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";
import { APPLICATION_STATUSES, type Application, type ApplicationStatus } from "@/lib/candidate";
import { formatDate } from "@/lib/format";

export function ApplicationTable({ initial }: { initial: Application[] }) {
  const t = useTranslations("candidateArea");
  const locale = useLocale();
  const [items, setItems] = useState(initial);
  const [filter, setFilter] = useState<ApplicationStatus | "">("");
  const [notes, setNotes] = useState<Record<string, string>>(() => Object.fromEntries(initial.map((a) => [a.id, a.notes ?? ""])));

  async function update(app: Application, body: { status: ApplicationStatus; notes?: string }) {
    const updated = await apiFetch<Application>(`/candidate/applications/${encodeURIComponent(app.job.slug)}`, { method: "PUT", json: body });
    setItems((all) => all.map((a) => (a.id === app.id ? updated : a)));
  }

  async function remove(app: Application) {
    await apiFetch(`/candidate/applications/${encodeURIComponent(app.job.slug)}`, { method: "DELETE" });
    setItems((all) => all.filter((a) => a.id !== app.id));
  }

  if (items.length === 0) return <EmptyState title={t("applicationsEmpty")} body={t("applicationsIntro")} />;
  const shown = filter ? items.filter((a) => a.status === filter) : items;
  return (
    <div className="space-y-4">
      <Select aria-label={t("statusFilter")} value={filter} onChange={(e) => setFilter(e.target.value as ApplicationStatus | "")} className="sm:max-w-xs">
        <option value="">{t("allStatuses")}</option>
        {APPLICATION_STATUSES.map((s) => <option key={s} value={s}>{t(`status.${s}`)}</option>)}
      </Select>
      <ul className="divide-y divide-line rounded-[var(--radius-panel)] ring-1 ring-line">
        {shown.map((a) => (
          <li key={a.id} className="grid gap-3 p-4 sm:grid-cols-[1fr_12rem]">
            <div className="min-w-0">
              <Link href={`/jobs/${a.job.slug}`} className="font-medium hover:text-electric">{a.job.title}</Link>
              <p className="text-sm text-muted">{a.job.company.name}</p>
              <p className="text-xs text-subtle">{t("appliedOn", { date: formatDate(a.applied_at, locale) })}{!a.job.open && <span className="ms-2"><Badge tone="warning">{t("closed")}</Badge></span>}</p>
              <div className="mt-3 flex gap-2">
                <Textarea aria-label={`${t("notes")}: ${a.job.title}`} rows={2} maxLength={2000} value={notes[a.id] ?? ""} onChange={(e) => setNotes((n) => ({ ...n, [a.id]: e.target.value }))} />
              </div>
              <div className="mt-2 flex gap-2">
                <Button type="button" size="sm" variant="secondary" onClick={() => update(a, { status: a.status, notes: notes[a.id] ?? "" })}>{t("saveNotes")}</Button>
                <Button type="button" size="sm" variant="ghost" onClick={() => remove(a)}>{t("remove")}</Button>
              </div>
            </div>
            <Select aria-label={`${t("statusLabel")}: ${a.job.title}`} value={a.status} onChange={(e) => update(a, { status: e.target.value as ApplicationStatus })}>
              {APPLICATION_STATUSES.map((s) => <option key={s} value={s}>{t(`status.${s}`)}</option>)}
            </Select>
          </li>
        ))}
      </ul>
    </div>
  );
}

"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, Select } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { apiFetch } from "@/lib/api";
import type { Preferences } from "@/lib/candidate";

export function NotificationSettings({ initial }: { initial: Preferences }) {
  const t = useTranslations("notify");
  const tc = useTranslations("candidateArea");
  const te = useTranslations("errors");
  const [prefs, setPrefs] = useState(initial);
  const [state, setState] = useState<{ busy: boolean; ok: boolean; error: boolean }>({ busy: false, ok: false, error: false });

  async function save() {
    setState({ busy: true, ok: false, error: false });
    try {
      setPrefs(await apiFetch<Preferences>("/candidate/notifications", { method: "PUT", json: prefs }));
      setState({ busy: false, ok: true, error: false });
    } catch {
      setState({ busy: false, ok: false, error: true });
    }
  }

  return (
    <section className="space-y-5">
      <h2 className="text-lg font-semibold">{t("title")}</h2>
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label={t("digest")}>{(id) => (
          <Select id={id} value={prefs.digest} onChange={(e) => setPrefs((p) => ({ ...p, digest: e.target.value as Preferences["digest"] }))}>
            <option value="off">{t("digestOff")}</option>
            <option value="daily">{t("digestDaily")}</option>
            <option value="weekly">{t("digestWeekly")}</option>
          </Select>
        )}</Field>
        <Field label={t("alertDefault")}>{(id) => (
          <Select id={id} value={prefs.alert_default} onChange={(e) => setPrefs((p) => ({ ...p, alert_default: e.target.value as Preferences["alert_default"] }))}>
            {(["instant", "daily", "weekly"] as const).map((f) => <option key={f} value={f}>{tc(`freq.${f}`)}</option>)}
          </Select>
        )}</Field>
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" className="size-4 accent-electric" checked={prefs.reminders} onChange={(e) => setPrefs((p) => ({ ...p, reminders: e.target.checked }))} />
        {t("reminders")}
      </label>
      <p className="text-xs text-subtle">{t("note")}</p>
      {state.error && <Alert>{te("generic")}</Alert>}
      {state.ok && <p role="status" className="text-sm font-medium text-success">{t("saved")}</p>}
      <Button type="button" loading={state.busy} onClick={save}>{t("save")}</Button>
    </section>
  );
}

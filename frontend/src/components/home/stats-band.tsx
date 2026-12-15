import { useLocale, useTranslations } from "next-intl";
import { formatNumber } from "@/lib/format";
import type { Stats } from "@/lib/types";

export function StatsBand({ stats }: { stats: Stats }) {
  const t = useTranslations("home");
  const locale = useLocale();
  const items = [
    [stats.active_jobs, t("statsActive")],
    [stats.companies, t("statsCompanies")],
    [stats.countries, t("statsCountries")],
    [stats.jobs_added_7d, t("statsWeek")],
  ] as const;
  return (
    <section aria-labelledby="stats-title">
      <h2 id="stats-title" className="sr-only">{t("statsTitle")}</h2>
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-[var(--radius-panel)] bg-line ring-1 ring-line md:grid-cols-4">
        {items.map(([value, label]) => (
          <div key={label} className="flex flex-col-reverse bg-white px-6 py-7">
            <dt className="mt-1.5 text-sm text-muted">{label}</dt>
            <dd className="tabular text-4xl font-semibold tracking-[-0.03em] text-navy">{formatNumber(value, locale)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

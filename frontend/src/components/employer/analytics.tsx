import { useLocale, useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import type { EmployerStats, HistoryItem } from "@/lib/employer";
import { formatDate, formatNumber } from "@/lib/format";
import { JobStatusBadge } from "./job-status";

/** Two lines: page views (solid) and Apply clicks (dashed), on a shared scale. */
function Chart({ series, label }: { series: EmployerStats["series"]; label: string }) {
  const width = 600;
  const height = 120;
  const max = Math.max(1, ...series.map((d) => Math.max(d.views, d.apply_clicks)));
  const x = (i: number) => (series.length > 1 ? (i / (series.length - 1)) * width : 0);
  const y = (v: number) => height - 4 - (v / max) * (height - 8);
  const line = (key: "views" | "apply_clicks") => series.map((d, i) => `${x(i).toFixed(1)},${y(d[key]).toFixed(1)}`).join(" ");
  return (
    <svg role="img" aria-label={label} viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" className="h-32 w-full">
      <polyline points={line("views")} fill="none" className="stroke-electric" strokeWidth={2} vectorEffect="non-scaling-stroke" />
      <polyline points={line("apply_clicks")} fill="none" className="stroke-violet" strokeWidth={2} strokeDasharray="5 4" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

export function EmployerAnalytics({ stats, history }: { stats: EmployerStats; history: HistoryItem[] }) {
  const t = useTranslations("employerArea");
  const locale = useLocale();
  const n = (v: number) => formatNumber(v, locale);
  const totals: [string, number][] = [[t("views"), stats.totals.views], [t("saves"), stats.totals.saves], [t("applyClicks"), stats.totals.apply_clicks]];
  const quiet = stats.totals.views + stats.totals.saves + stats.totals.apply_clicks === 0;
  return (
    <div className="space-y-8">
      <dl className="grid grid-cols-3 gap-px overflow-hidden rounded-[var(--radius-panel)] bg-line ring-1 ring-line">
        {totals.map(([label, value]) => (
          <div key={label} className="flex flex-col-reverse bg-white px-4 py-4">
            <dt className="mt-1 text-sm text-muted">{label}</dt>
            <dd className="tabular text-2xl font-semibold text-navy">{n(value)}</dd>
          </div>
        ))}
      </dl>
      <section className="rounded-[var(--radius-panel)] p-5 ring-1 ring-line">
        <div className="mb-3 flex flex-wrap items-center gap-4 text-sm text-muted">
          <span className="inline-flex items-center gap-2"><span aria-hidden className="h-0.5 w-5 bg-electric" />{t("views")}</span>
          <span className="inline-flex items-center gap-2"><span aria-hidden className="h-0.5 w-5 border-t-2 border-dashed border-violet" />{t("applyClicks")}</span>
        </div>
        {quiet ? <p className="text-sm text-muted">{t("noActivity")}</p> : <Chart series={stats.series} label={t("seriesLabel")} />}
      </section>
      {stats.jobs.length > 0 && (
        <div className="overflow-x-auto rounded-[var(--radius-panel)] ring-1 ring-line">
          <table className="w-full min-w-[560px] text-sm">
            <thead className="bg-mist text-xs text-muted">
              <tr>{[t("colJob"), t("colStatus"), t("views"), t("saves"), t("applyClicks")].map((h) => <th key={h} className="px-3 py-2.5 text-start font-medium">{h}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-line">
              {stats.jobs.map((j) => (
                <tr key={j.id}>
                  <td className="px-3 py-2"><Link href={`/employer/jobs/${j.id}`} className="font-medium text-electric hover:underline">{j.title}</Link></td>
                  <td className="px-3 py-2"><JobStatusBadge status={j.status} /></td>
                  <td className="tabular px-3 py-2">{n(j.views)}</td>
                  <td className="tabular px-3 py-2">{n(j.saves)}</td>
                  <td className="tabular px-3 py-2">{n(j.apply_clicks)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <section>
        <h2 className="mb-3 text-lg font-semibold">{t("historyTitle")}</h2>
        {history.length === 0 ? <p className="text-sm text-muted">{t("historyEmpty")}</p> : (
          <ul className="divide-y divide-line rounded-[var(--radius-panel)] ring-1 ring-line">
            {history.map((h) => (
              <li key={h.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
                <span className="font-medium">{h.title} <JobStatusBadge status={h.status} /></span>
                <span className="text-muted">{t("opened")} {h.published_at ? formatDate(h.published_at, locale) : "—"} · {t("ended")} {formatDate(h.closed_at, locale)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

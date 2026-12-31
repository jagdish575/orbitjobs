import { getTranslations, setRequestLocale } from "next-intl/server";
import { requireRole } from "@/lib/guard";
import { EmployerAnalytics } from "@/components/employer/analytics";
import { AreaShell } from "@/components/profile/area-header";
import { EmployerNav } from "@/components/profile/candidate-nav";
import { Link } from "@/i18n/navigation";
import type { EmployerStats, HistoryItem } from "@/lib/employer";
import { serverApi } from "@/lib/server-api";

const RANGES = [7, 30, 90];

export default async function AnalyticsPage({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<{ days?: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  await requireRole("employer", locale, "/employer/analytics");
  const t = await getTranslations("employerArea");
  const asked = Number((await searchParams).days);
  const days = RANGES.includes(asked) ? asked : 30;
  const [stats, history] = await Promise.all([
    serverApi<EmployerStats>(`/employer/stats?days=${days}`),
    serverApi<{ items: HistoryItem[] }>("/employer/history"),
  ]);
  return (
    <AreaShell title={t("analyticsTitle")} nav={<EmployerNav current="/employer/analytics" />}>
      <p className="mb-5 max-w-2xl text-[15px] text-muted">{t("analyticsIntro")}</p>
      <nav aria-label={t("analyticsTitle")} className="mb-6 flex gap-1">
        {RANGES.map((d) => (
          <Link key={d} href={`/employer/analytics?days=${d}`} aria-current={d === days ? "page" : undefined}
            className="rounded-md px-3 py-1.5 text-sm text-muted ring-1 ring-line hover:text-ink aria-[current=page]:bg-navy aria-[current=page]:text-white aria-[current=page]:ring-navy">
            {t("lastDays", { count: d })}
          </Link>
        ))}
      </nav>
      <EmployerAnalytics stats={stats} history={history.items} />
    </AreaShell>
  );
}

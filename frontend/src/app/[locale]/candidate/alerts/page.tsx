import { getTranslations, setRequestLocale } from "next-intl/server";
import { AlertList } from "@/components/candidate/alert-list";
import { AreaShell } from "@/components/profile/area-header";
import { CandidateNav } from "@/components/profile/candidate-nav";
import { buttonClass } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import type { JobAlert } from "@/lib/candidate";
import { serverApi } from "@/lib/server-api";

export default async function AlertsPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("candidateArea");
  const tn = await getTranslations("nav");
  const { items } = await serverApi<{ items: JobAlert[] }>("/candidate/alerts");
  return (
    <AreaShell title={t("alertsTitle")} nav={<CandidateNav current="/candidate/alerts" />}>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-prose text-muted">{t("alertsIntro")}</p>
        <Link href="/jobs" className={buttonClass("secondary", "sm")}>{tn("jobs")}</Link>
      </div>
      <AlertList initial={items} />
    </AreaShell>
  );
}

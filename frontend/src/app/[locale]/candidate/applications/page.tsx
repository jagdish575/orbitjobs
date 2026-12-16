import { getTranslations, setRequestLocale } from "next-intl/server";
import { ApplicationTable } from "@/components/candidate/application-table";
import { AreaShell } from "@/components/profile/area-header";
import { CandidateNav } from "@/components/profile/candidate-nav";
import type { Application } from "@/lib/candidate";
import { serverApi } from "@/lib/server-api";

export default async function ApplicationsPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("candidateArea");
  const { items } = await serverApi<{ items: Application[] }>("/candidate/applications");
  return (
    <AreaShell title={t("applicationsTitle")} nav={<CandidateNav current="/candidate/applications" />}>
      <p className="mb-6 max-w-prose text-muted">{t("applicationsIntro")}</p>
      <ApplicationTable initial={items} />
    </AreaShell>
  );
}

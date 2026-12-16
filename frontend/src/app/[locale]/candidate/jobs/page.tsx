import { getTranslations, setRequestLocale } from "next-intl/server";
import { MatchedJobList } from "@/components/candidate/matched-job-list";
import { AreaShell } from "@/components/profile/area-header";
import { CandidateNav } from "@/components/profile/candidate-nav";
import { buttonClass } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import type { RecommendedPage } from "@/lib/candidate";
import { serverApi } from "@/lib/server-api";

export default async function RecommendedJobsPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("candidateArea");
  const tm = await getTranslations("match");
  const page = await serverApi<RecommendedPage>("/candidate/recommended?page_size=50");
  const percents = Object.fromEntries(page.items.map((j) => [j.slug, j.match_percent]));
  return (
    <AreaShell title={t("recommendedTitle")} nav={<CandidateNav current="/candidate/jobs" />}>
      <p className="max-w-prose text-muted">{t("recommendedIntro")}</p>
      <p className="mt-1 text-xs text-subtle">{tm("note")}</p>
      <div className="mt-6">
        {page.items.length === 0 ? (
          <EmptyState title={t("recommendedEmpty")} body={t("recommendedEmptyBody")} action={<Link href="/candidate/profile" className={buttonClass("primary")}>{tm("hintLink")}</Link>} />
        ) : (
          <MatchedJobList jobs={page.items} percents={percents} />
        )}
      </div>
    </AreaShell>
  );
}

import { getTranslations, setRequestLocale } from "next-intl/server";
import { SaveButton } from "@/components/candidate/save-button";
import { JobRow } from "@/components/jobs/job-row";
import { AreaShell } from "@/components/profile/area-header";
import { CandidateNav } from "@/components/profile/candidate-nav";
import { Badge, EmptyState } from "@/components/ui/misc";
import type { SavedItem } from "@/lib/candidate";
import { serverApi } from "@/lib/server-api";

export default async function SavedJobsPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("candidateArea");
  const { items } = await serverApi<{ items: SavedItem[] }>("/candidate/saved");
  return (
    <AreaShell title={t("savedTitle")} nav={<CandidateNav current="/candidate/saved" />}>
      {items.length === 0 ? (
        <EmptyState title={t("savedEmpty")} body={t("savedEmptyBody")} />
      ) : (
        <ul className="divide-y divide-line">
          {items.map((job) => (
            <JobRow key={job.slug} job={job} extra={<>{!job.open && <Badge tone="warning">{t("closed")}</Badge>}<SaveButton slug={job.slug} initial /></>} />
          ))}
        </ul>
      )}
    </AreaShell>
  );
}

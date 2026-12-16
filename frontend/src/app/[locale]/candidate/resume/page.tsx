import { getTranslations, setRequestLocale } from "next-intl/server";
import { AreaShell } from "@/components/profile/area-header";
import { CandidateNav } from "@/components/profile/candidate-nav";
import { ResumeManager } from "@/components/resume/resume-manager";
import type { Resume } from "@/lib/candidate";
import { serverApi } from "@/lib/server-api";

export default async function ResumePage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("resume");
  const resumes = await serverApi<Resume[]>("/candidate/resumes");
  return (
    <AreaShell title={t("title")} nav={<CandidateNav current="/candidate/resume" />}>
      <ResumeManager initial={resumes} />
    </AreaShell>
  );
}

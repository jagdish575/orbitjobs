import { getTranslations, setRequestLocale } from "next-intl/server";
import { AreaShell } from "@/components/profile/area-header";
import { CandidateNav } from "@/components/profile/candidate-nav";
import { ProfileBuilder } from "@/components/profile/profile-builder";
import { serverApi } from "@/lib/server-api";
import type { CandidateProfile } from "@/lib/types";

export default async function CandidateProfilePage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("profile");
  const profile = await serverApi<CandidateProfile>("/candidate/profile");
  return (
    <AreaShell title={t("title")} nav={<CandidateNav current="/candidate/profile" />}>
      <ProfileBuilder initial={profile} />
    </AreaShell>
  );
}

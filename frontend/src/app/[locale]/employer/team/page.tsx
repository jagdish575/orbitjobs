import { getTranslations, setRequestLocale } from "next-intl/server";
import { requireRole } from "@/lib/guard";
import { TeamManager } from "@/components/employer/team-manager";
import { AreaShell } from "@/components/profile/area-header";
import { EmployerNav } from "@/components/profile/candidate-nav";
import type { Team } from "@/lib/employer";
import { getMe, serverApi } from "@/lib/server-api";

export default async function TeamPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  await requireRole("employer", locale, "/employer/team");
  const t = await getTranslations("employerArea");
  const [me, team] = await Promise.all([getMe(), serverApi<Team>("/employer/team")]);
  return (
    <AreaShell title={t("teamTitle")} nav={<EmployerNav current="/employer/team" />}>
      <p className="mb-6 max-w-2xl text-[15px] text-muted">{t("teamIntro")}</p>
      <div className="max-w-2xl"><TeamManager team={team} selfId={me?.id ?? ""} /></div>
    </AreaShell>
  );
}

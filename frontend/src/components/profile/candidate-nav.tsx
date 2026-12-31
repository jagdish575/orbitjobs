import { getTranslations } from "next-intl/server";
import { AreaNav } from "./area-header";

export async function CandidateNav({ current }: { current: string }) {
  const t = await getTranslations("nav");
  return (
    <AreaNav
      current={current}
      items={[
        { href: "/candidate/dashboard", label: t("dashboard") },
        { href: "/candidate/jobs", label: t("jobsForYou") },
        { href: "/candidate/saved", label: t("saved") },
        { href: "/candidate/applications", label: t("applications") },
        { href: "/candidate/alerts", label: t("alerts") },
        { href: "/candidate/resume", label: t("resume") },
        { href: "/candidate/profile", label: t("profile") },
        { href: "/candidate/settings", label: t("settings") },
      ]}
    />
  );
}

export async function EmployerNav({ current }: { current: string }) {
  const t = await getTranslations("nav");
  const tc = await getTranslations("footer");
  const te = await getTranslations("employerArea");
  return (
    <AreaNav
      current={current}
      items={[
        { href: "/employer/dashboard", label: t("dashboard") },
        { href: "/employer/jobs", label: te("navJobs") },
        { href: "/employer/analytics", label: te("navAnalytics") },
        { href: "/employer/team", label: te("navTeam") },
        { href: "/employer/company", label: tc("company") },
        { href: "/employer/settings", label: t("settings") },
      ]}
    />
  );
}

import { getTranslations, setRequestLocale } from "next-intl/server";
import { AreaShell } from "@/components/profile/area-header";
import { EmployerNav } from "@/components/profile/candidate-nav";
import { buttonClass } from "@/components/ui/button";
import { Alert, Badge } from "@/components/ui/misc";
import { CompanyLogo } from "@/components/jobs/job-row";
import { Link, redirect } from "@/i18n/navigation";
import type { EmployerProfile } from "@/lib/company";
import { serverApiOrNull } from "@/lib/server-api";

const tone = { verified: "success", pending: "warning", rejected: "danger", unverified: "neutral" } as const;

export default async function EmployerDashboard({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("dashboard");
  const profile = await serverApiOrNull<EmployerProfile>("/employer/profile");
  if (!profile) return redirect({ href: "/onboarding", locale });
  const status = profile.company.verification_status as keyof typeof tone;

  return (
    <AreaShell title={t("employerTitle", { company: profile.company.name })} nav={<EmployerNav current="/employer/dashboard" />}>
      <div className="grid gap-6 md:grid-cols-2">
        <section className="rounded-[var(--radius-panel)] p-6 ring-1 ring-line">
          <div className="flex items-center gap-3">
            <CompanyLogo name={profile.company.name} url={profile.company.logo_url} />
            <div>
              <h2 className="font-semibold">{profile.company.name}</h2>
              <p className="mt-0.5 flex items-center gap-2 text-sm text-muted">{t("verification")} <Badge tone={tone[status]}>{t(`status.${status}`)}</Badge></p>
            </div>
          </div>
          {status === "pending" && <p className="mt-4 text-sm text-muted">{t("pendingBody")}</p>}
          <div className="mt-4">
            <Alert tone={profile.email_domain_matches ? "success" : "info"}>{profile.email_domain_matches ? t("domainMatch") : t("domainMismatch")}</Alert>
          </div>
          <div className="mt-5 flex flex-wrap gap-2">
            <Link href="/employer/company" className={buttonClass("primary")}>{t("editCompany")}</Link>
          </div>
        </section>
        <section className="rounded-[var(--radius-panel)] bg-mist p-6">
          <h2 className="font-semibold">{t("postingTitle")}</h2>
          <p className="mt-2 text-[15px] leading-6 text-muted">{t("postingBody")}</p>
        </section>
      </div>
    </AreaShell>
  );
}

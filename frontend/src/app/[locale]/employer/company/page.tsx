import { getTranslations, setRequestLocale } from "next-intl/server";
import { CompanyForm } from "@/components/forms/company-form";
import { AreaShell } from "@/components/profile/area-header";
import { EmployerNav } from "@/components/profile/candidate-nav";
import { LogoUpload } from "@/components/profile/logo-upload";
import { redirect } from "@/i18n/navigation";
import { toCompanyValues, type EmployerProfile } from "@/lib/company";
import { serverApiOrNull } from "@/lib/server-api";

export default async function EmployerCompanyPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("settings");
  const tc = await getTranslations("footer");
  const profile = await serverApiOrNull<EmployerProfile>("/employer/profile");
  if (!profile) return redirect({ href: "/onboarding", locale });
  return (
    <AreaShell title={tc("company")} nav={<EmployerNav current="/employer/company" />}>
      <section className="mb-8">
        <h2 className="mb-3 text-sm font-medium">{t("logo")}</h2>
        <LogoUpload name={profile.company.name} initialUrl={profile.company.logo_url} />
      </section>
      <CompanyForm initial={toCompanyValues(profile)} />
    </AreaShell>
  );
}

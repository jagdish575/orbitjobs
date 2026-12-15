import { getTranslations, setRequestLocale } from "next-intl/server";
import { AddRoleButton } from "@/components/forms/add-role";
import { CompanyForm } from "@/components/forms/company-form";
import { toCompanyValues, type EmployerProfile } from "@/lib/company";
import { ResendVerification } from "@/components/forms/resend-verification";
import { buttonClass } from "@/components/ui/button";
import { Link, redirect } from "@/i18n/navigation";
import { getMe, serverApiOrNull } from "@/lib/server-api";

export default async function OnboardingPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const me = await getMe();
  if (!me) return redirect({ href: "/login?next=/onboarding", locale });
  const t = await getTranslations("onboarding");
  const ta = await getTranslations("auth");

  if (!me.email_verified) {
    return (
      <div className="space-y-5">
        <h1 className="text-2xl font-semibold tracking-[-0.02em]">{ta("verifyTitle")}</h1>
        <p className="text-muted">{ta("verifyPending", { email: me.email })}</p>
        <ResendVerification />
      </div>
    );
  }

  const isEmployer = me.roles.includes("employer");
  const isCandidate = me.roles.includes("candidate");
  const employer = isEmployer ? await serverApiOrNull<EmployerProfile>("/employer/profile") : null;

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-semibold tracking-[-0.02em]">{t("title", { name: me.full_name.split(" ")[0] })}</h1>

      {isEmployer && !employer && (
        <section className="space-y-4">
          <div>
            <h2 className="text-lg font-semibold">{t("employerTitle")}</h2>
            <p className="mt-1 text-sm text-muted">{t("employerBody")}</p>
          </div>
          <CompanyForm initial={toCompanyValues(null, me.full_name, me.email)} redirectTo="/employer/dashboard" />
        </section>
      )}

      {isCandidate && (
        <section className="space-y-3">
          <h2 className="text-lg font-semibold">{t("candidateTitle")}</h2>
          <p className="text-sm text-muted">{t("candidateBody")}</p>
          <Link href="/candidate/profile" className={buttonClass("primary", "lg")}>{t("candidateCta")}</Link>
        </section>
      )}

      {isEmployer && employer && (
        <Link href="/employer/dashboard" className={buttonClass("primary", "lg")}>{ta("continue")}</Link>
      )}

      <div className="border-t border-line pt-5">
        {!isEmployer && <AddRoleButton role="employer" label={t("alsoHiring")} />}
        {!isCandidate && <AddRoleButton role="candidate" label={t("alsoLooking")} />}
      </div>
    </div>
  );
}

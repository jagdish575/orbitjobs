import { getTranslations, setRequestLocale } from "next-intl/server";
import { AreaShell } from "@/components/profile/area-header";
import { CandidateNav } from "@/components/profile/candidate-nav";
import { CompletionRing } from "@/components/profile/completion-ring";
import { buttonClass } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { serverApi } from "@/lib/server-api";
import type { CandidateProfile } from "@/lib/types";

export default async function CandidateDashboard({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("dashboard");
  const tp = await getTranslations("profile");
  const profile = await serverApi<CandidateProfile>("/candidate/profile");

  return (
    <AreaShell title={t("candidateTitle", { name: profile.full_name.split(" ")[0] })} nav={<CandidateNav current="/candidate/dashboard" />}>
      <div className="grid gap-6 md:grid-cols-2">
        <section className="rounded-[var(--radius-panel)] p-6 ring-1 ring-line">
          <h2 className="text-sm font-medium text-muted">{t("profileCard")}</h2>
          <div className="mt-4"><CompletionRing percent={profile.completion_percent} label={tp("completion", { percent: profile.completion_percent })} /></div>
          <p className="mt-3 text-sm text-muted">{tp("completionHint")}</p>
          <div className="mt-5 flex flex-wrap gap-2">
            <Link href="/candidate/profile" className={buttonClass("primary")}>{t("editProfile")}</Link>
            <Link href="/jobs" className={buttonClass("secondary")}>{t("searchJobs")}</Link>
          </div>
        </section>
        <section className="rounded-[var(--radius-panel)] bg-mist p-6">
          <h2 className="font-semibold">{t("comingTitle")}</h2>
          <p className="mt-2 text-[15px] leading-6 text-muted">{t("comingBody")}</p>
        </section>
      </div>
    </AreaShell>
  );
}

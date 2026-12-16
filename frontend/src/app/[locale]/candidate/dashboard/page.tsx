import { getTranslations, setRequestLocale } from "next-intl/server";
import { DigestCard } from "@/components/candidate/digest-card";
import { MatchBadge } from "@/components/candidate/match-panel";
import { AreaShell } from "@/components/profile/area-header";
import { CandidateNav } from "@/components/profile/candidate-nav";
import { CompletionRing } from "@/components/profile/completion-ring";
import { buttonClass } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { APPLICATION_STATUSES, type Preferences, type RecommendedPage, type Summary } from "@/lib/candidate";
import { serverApi } from "@/lib/server-api";
import type { CandidateProfile } from "@/lib/types";

export default async function CandidateDashboard({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("dashboard");
  const tp = await getTranslations("profile");
  const ta = await getTranslations("candidateArea");
  const [profile, summary, prefs, top] = await Promise.all([
    serverApi<CandidateProfile>("/candidate/profile"),
    serverApi<Summary>("/candidate/summary"),
    serverApi<Preferences>("/candidate/notifications"),
    serverApi<RecommendedPage>("/candidate/recommended?page_size=3"),
  ]);
  const statuses = APPLICATION_STATUSES.filter((s) => summary.applications_by_status[s]);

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
          {!summary.has_resume && (
            <p className="mt-5 text-sm">
              {ta("resumePrompt")} <Link href="/candidate/resume" className="ms-1 text-electric hover:underline">{ta("resumeCta")}</Link>
            </p>
          )}
        </section>

        <section className="rounded-[var(--radius-panel)] p-6 ring-1 ring-line">
          <div className="flex items-baseline justify-between gap-3">
            <h2 className="font-semibold">{ta("topMatches")}</h2>
            <Link href="/candidate/jobs" className="text-sm text-electric hover:underline">{ta("seeAll")}</Link>
          </div>
          {top.items.length === 0 ? (
            <p className="mt-3 text-sm text-muted">{ta("recommendedEmptyBody")}</p>
          ) : (
            <ul className="mt-3 space-y-3">
              {top.items.map((j) => (
                <li key={j.slug} className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <Link href={`/jobs/${j.slug}`} className="font-medium hover:text-electric">{j.title}</Link>
                    <p className="text-sm text-muted">{j.company.name}</p>
                  </div>
                  <MatchBadge percent={j.match_percent} />
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-[var(--radius-panel)] p-6 ring-1 ring-line">
          <h2 className="font-semibold">{ta("applicationsCount")}</h2>
          {statuses.length === 0 ? (
            <p className="mt-3 text-sm text-muted">{ta("noApplications")}</p>
          ) : (
            <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
              {statuses.map((s) => (
                <div key={s} className="flex justify-between gap-2 rounded-[var(--radius-control)] bg-mist px-3 py-2">
                  <dt>{ta(`status.${s}`)}</dt><dd className="tabular font-semibold">{summary.applications_by_status[s]}</dd>
                </div>
              ))}
            </dl>
          )}
          <p className="mt-4 text-sm"><Link href="/candidate/saved" className="text-electric hover:underline">{ta("savedCount", { count: summary.saved })}</Link></p>
        </section>

        <section className="rounded-[var(--radius-panel)] p-6 ring-1 ring-line">
          <h2 className="font-semibold">{ta("recentTitle")}</h2>
          {summary.recent_views.length === 0 ? (
            <p className="mt-3 text-sm text-muted">{ta("noApplications")}</p>
          ) : (
            <ul className="mt-3 space-y-2 text-sm">
              {summary.recent_views.map((v) => (
                <li key={v.slug}><Link href={`/jobs/${v.slug}`} className="hover:text-electric">{v.title}</Link> <span className="text-muted">· {v.company.name}</span></li>
              ))}
            </ul>
          )}
        </section>

        {prefs.digest === "off" && <div className="md:col-span-2"><DigestCard /></div>}
      </div>
    </AreaShell>
  );
}

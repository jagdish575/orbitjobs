"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Badge, Skeleton } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";
import type { Match, MatchFactor } from "@/lib/candidate";

function range(detail: MatchFactor["detail"]): string {
  const { min, max } = detail;
  if (min != null && max != null) return `${min}–${max}`;
  if (min != null) return `${min}+`;
  return `≤ ${max}`;
}

export function MatchPanel({ match }: { match: Match }) {
  const t = useTranslations("match");
  if (!match.available) {
    return (
      <div className="rounded-[var(--radius-panel)] p-5 ring-1 ring-line">
        <p className="text-sm font-medium">{t("hint")}</p>
        <Link href="/candidate/profile" className="mt-2 inline-block text-sm text-electric hover:underline">{t("hintLink")}</Link>
      </div>
    );
  }
  const line = (f: MatchFactor): string => {
    switch (f.name) {
      case "skills":
        return t("factor.skills", { matched: Number(f.detail.matched), total: Number(f.detail.total) });
      case "title":
        return t("factor.title");
      case "experience":
        return f.score >= 1
          ? t("factor.experienceFits", { years: Number(f.detail.years) })
          : t("factor.experienceOff", { years: Number(f.detail.years), range: range(f.detail) });
      case "location": {
        const kind = String(f.detail.kind);
        const base = kind.replace(/_workplace_mismatch$/, "");
        const text = t(`factor.location.${base as "remote_ok"}`);
        return kind.endsWith("_workplace_mismatch") ? `${text} ${t("factor.workplaceMismatch")}` : text;
      }
      case "employment":
        return f.score >= 1 ? t("factor.employmentYes") : t("factor.employmentNo");
      case "salary":
        return f.score >= 1 ? t("factor.salaryYes") : t("factor.salaryNo");
    }
  };
  return (
    <section className="rounded-[var(--radius-panel)] p-5 ring-1 ring-line" aria-label={t("title")}>
      <p className="text-2xl font-semibold tabular">{t("percent", { percent: match.percent })}</p>
      <ul className="mt-4 space-y-2.5 text-sm">
        {match.factors.map((f) => (
          <li key={f.name}>
            <div className="flex items-center justify-between gap-3">
              <span>{line(f)}</span>
            </div>
            <meter className="mt-1 h-1.5 w-full" min={0} max={1} value={f.score} aria-hidden />
          </li>
        ))}
      </ul>
      {match.matching_skills.length > 0 && (
        <div className="mt-4">
          <p className="text-xs font-medium text-muted">{t("matching")}</p>
          <ul className="mt-1.5 flex flex-wrap gap-1.5">{match.matching_skills.map((s) => <li key={s}><Badge tone="success">{s}</Badge></li>)}</ul>
        </div>
      )}
      {match.missing_skills.length > 0 && (
        <div className="mt-3">
          <p className="text-xs font-medium text-muted">{t("missing")}</p>
          <ul className="mt-1.5 flex flex-wrap gap-1.5">{match.missing_skills.map((s) => <li key={s}><Badge>{s}</Badge></li>)}</ul>
        </div>
      )}
      <p className="mt-4 text-xs text-subtle">{t("note")}</p>
    </section>
  );
}

/** Loads the match for one job; only rendered for signed-in candidates. */
export function MatchPanelLoader({ slug }: { slug: string }) {
  const [match, setMatch] = useState<Match | null>(null);
  useEffect(() => {
    apiFetch<Match>(`/jobs/${encodeURIComponent(slug)}/match`).then(setMatch).catch(() => setMatch(null));
  }, [slug]);
  return match ? <MatchPanel match={match} /> : <Skeleton className="h-40 w-full" />;
}

export function MatchBadge({ percent }: { percent: number | null | undefined }) {
  const t = useTranslations("match");
  if (percent == null) return null;
  return <Badge tone={percent >= 70 ? "success" : percent >= 50 ? "blue" : "neutral"}>{t("percent", { percent })}</Badge>;
}

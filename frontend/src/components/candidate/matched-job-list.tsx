"use client";

import { useEffect, useState } from "react";
import { JobRow } from "@/components/jobs/job-row";
import { apiFetch } from "@/lib/api";
import type { SavedItem } from "@/lib/candidate";
import type { JobCard } from "@/lib/types";
import { MatchBadge } from "./match-panel";
import { SaveButton } from "./save-button";

/** Job cards for signed-in candidates: match percent (one request per page) and a save button. */
export function MatchedJobList({ jobs, percents }: { jobs: JobCard[]; percents?: Record<string, number> }) {
  const [matches, setMatches] = useState<Record<string, number | null>>(percents ?? {});
  const [saved, setSaved] = useState<Set<string> | null>(null);
  const slugs = jobs.map((j) => j.slug).join(",");

  useEffect(() => {
    const list = slugs ? slugs.split(",") : [];
    if (!percents && list.length) {
      apiFetch<Record<string, number | null>>("/candidate/matches", { method: "POST", json: { slugs: list } }).then(setMatches).catch(() => null);
    }
    apiFetch<{ items: SavedItem[] }>("/candidate/saved").then((r) => setSaved(new Set(r.items.map((i) => i.slug)))).catch(() => setSaved(new Set()));
  }, [slugs, percents]);

  return (
    <ul className="divide-y divide-line">
      {jobs.map((job) => (
        <JobRow
          key={job.slug}
          job={job}
          extra={
            <>
              <MatchBadge percent={matches[job.slug]} />
              {saved && <SaveButton slug={job.slug} initial={saved.has(job.slug)} />}
            </>
          }
        />
      ))}
    </ul>
  );
}

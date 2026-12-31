"use client";

import { useEffect } from "react";

/** Counts one view of a job page for the employer's analytics. The server keeps only a daily
 *  total per job (nothing about the visitor) and ignores repeat views within 30 minutes and bots. */
export function PageViewBeacon({ slug }: { slug: string }) {
  useEffect(() => {
    const url = `/api/jobs/${encodeURIComponent(slug)}/view`;
    try {
      if (typeof navigator.sendBeacon === "function") navigator.sendBeacon(url);
      else void fetch(url, { method: "POST", keepalive: true, credentials: "omit" });
    } catch {
      /* analytics must never break the page */
    }
  }, [slug]);
  return null;
}

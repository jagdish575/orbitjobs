"use client";

import { useEffect } from "react";
import { apiFetch } from "@/lib/api";

/** Adds the job to the candidate's recently viewed list. */
export function RecordView({ slug }: { slug: string }) {
  useEffect(() => {
    apiFetch(`/candidate/views/${encodeURIComponent(slug)}`, { method: "POST" }).catch(() => null);
  }, [slug]);
  return null;
}

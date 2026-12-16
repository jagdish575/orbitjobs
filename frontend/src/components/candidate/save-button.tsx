"use client";

import { Bookmark, BookmarkCheck } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { apiFetch } from "@/lib/api";

export function SaveButton({ slug, initial, className = "" }: { slug: string; initial: boolean; className?: string }) {
  const t = useTranslations("candidateArea");
  const [saved, setSaved] = useState(initial);
  const [busy, setBusy] = useState(false);

  async function toggle() {
    const next = !saved;
    setSaved(next);
    setBusy(true);
    try {
      await apiFetch(`/candidate/saved/${encodeURIComponent(slug)}`, { method: next ? "PUT" : "DELETE" });
    } catch {
      setSaved(!next);
    } finally {
      setBusy(false);
    }
  }

  return (
    <button
      type="button" aria-pressed={saved} disabled={busy} onClick={toggle}
      className={`relative z-10 inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm ring-1 ring-line hover:ring-electric aria-pressed:bg-electric/10 aria-pressed:text-electric-deep aria-pressed:ring-electric ${className}`}
    >
      {saved ? <BookmarkCheck className="size-4" aria-hidden /> : <Bookmark className="size-4" aria-hidden />}
      {saved ? t("saved") : t("save")}
    </button>
  );
}

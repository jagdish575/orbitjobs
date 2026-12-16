"use client";

import { FileUp } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useRef, useState } from "react";
import { ApiError } from "@/lib/api";
import { RESUME_ACCEPT, RESUME_ERRORS, uploadResume, type UploadResult } from "@/lib/candidate";

export function ResumeUpload({ onUploaded }: { onUploaded: (result: UploadResult) => void }) {
  const t = useTranslations("resume");
  const te = useTranslations("errors");
  const inputId = useId();
  const input = useRef<HTMLInputElement>(null);
  const [useAi, setUseAi] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function upload(file: File) {
    setBusy(true);
    setError(null);
    try {
      onUploaded(await uploadResume(file, useAi));
    } catch (err) {
      const code = err instanceof ApiError ? err.code : "error";
      setError((RESUME_ERRORS as readonly string[]).includes(code) ? t(`errors.${code}`) : code === "network" ? te("network") : te("generic"));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  return (
    <div className="rounded-[var(--radius-panel)] border border-dashed border-line p-6">
      <input
        ref={input} id={inputId} type="file" accept={RESUME_ACCEPT} className="sr-only" disabled={busy}
        aria-label={t("choose")}
        onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])}
      />
      <label htmlFor={inputId} className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-electric px-4 py-2.5 font-medium text-white hover:bg-electric/90 has-[:focus-visible]:outline-2 aria-disabled:opacity-60" aria-disabled={busy}>
        <FileUp className="size-4" aria-hidden />
        {busy ? t("reading") : t("upload")}
      </label>
      <p className="mt-3 text-sm text-muted">{t("hint")}</p>
      <label className="mt-4 flex items-start gap-2 text-sm">
        <input type="checkbox" className="mt-0.5 size-4 accent-electric" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} />
        <span>{t("useAi")}</span>
      </label>
      {error && <p role="alert" className="mt-3 text-sm text-danger">{error}</p>}
    </div>
  );
}

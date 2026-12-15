"use client";

import { useTranslations } from "next-intl";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";

function csrf(): string {
  return document.cookie.split("; ").find((c) => c.startsWith("jo_csrf="))?.split("=")[1] ?? "";
}

/** Multipart upload to an image endpoint; the server validates and re-encodes. */
export function ImageUpload<T>({ endpoint, label, hint, onUploaded }: { endpoint: string; label: string; hint: string; onUploaded: (body: T) => void }) {
  const te = useTranslations("errors");
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function upload(file: File) {
    setBusy(true);
    setError(null);
    try {
      if (!csrf()) await fetch("/api/auth/csrf", { credentials: "include" });
      const data = new FormData();
      data.append("file", file);
      const response = await fetch(`/api${endpoint}`, { method: "POST", body: data, credentials: "include", headers: { "X-CSRF-Token": decodeURIComponent(csrf()) } });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new ApiError(response.status, body.detail?.code ?? "error", body.detail?.message ?? te("generic"));
      onUploaded(body as T);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : te("network"));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  return (
    <div className="space-y-1.5">
      <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" className="sr-only" tabIndex={-1} aria-hidden onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
      <Button type="button" variant="secondary" size="sm" loading={busy} onClick={() => input.current?.click()}>{label}</Button>
      <p className="text-xs text-subtle">{hint}</p>
      {error && <p role="alert" className="text-sm text-danger">{error}</p>}
    </div>
  );
}

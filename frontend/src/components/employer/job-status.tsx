import { useTranslations } from "next-intl";
import { Alert, Badge } from "@/components/ui/misc";

const TONE: Record<string, "success" | "warning" | "danger" | "neutral" | "blue"> = {
  active: "success",
  verified: "success",
  pending_verification: "blue",
  needs_review: "warning",
  draft: "danger",
  rejected: "danger",
};

export function JobStatusBadge({ status }: { status: string }) {
  const t = useTranslations("employerArea.status");
  return <Badge tone={TONE[status] ?? "neutral"}>{t.has(status) ? t(status) : status}</Badge>;
}

/** What the job's status means and what the employer can do about it. */
export function JobStatusNote({ status, reason }: { status: string; reason: string | null }) {
  const t = useTranslations("employerArea.reason");
  const key = reason && t.has(reason) ? reason : status === "active" || status === "verified" ? "live" : null;
  if (!key) return null;
  const tone = key === "live" ? "success" : status === "draft" || status === "rejected" ? "danger" : "info";
  return <Alert tone={tone}>{t(key)}</Alert>;
}


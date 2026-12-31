import { useTranslations } from "next-intl";

/** The one-line explanation of why a job is not live, for lists. */
export function ReasonText({ reason }: { reason: string | null }) {
  const t = useTranslations("employerArea.reason");
  if (!reason || !t.has(reason)) return null;
  return <p className="mt-1 text-sm text-warning">{t(reason)}</p>;
}

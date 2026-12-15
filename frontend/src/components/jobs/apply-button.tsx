import { ExternalLink } from "lucide-react";
import { useTranslations } from "next-intl";
import { buttonClass } from "@/components/ui/button";

/** Plain link through /api/jobs/{slug}/apply: the backend records the click and 302s to the employer. */
export function ApplyButton({ slug, domain, className }: { slug: string; domain: string | null; className?: string }) {
  const t = useTranslations("jobs");
  if (!domain) return null;
  return (
    <a href={`/api/jobs/${encodeURIComponent(slug)}/apply`} target="_blank" rel="noopener nofollow" className={buttonClass("primary", "lg", className)}>
      {t("applyOn", { domain })}
      <ExternalLink className="size-4" aria-hidden />
    </a>
  );
}

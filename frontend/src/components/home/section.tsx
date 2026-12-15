import type { ReactNode } from "react";
import { Link } from "@/i18n/navigation";

export function SectionHeader({ id, title, href, linkLabel }: { id: string; title: string; href?: string; linkLabel?: string }) {
  return (
    <div className="mb-6 flex items-end justify-between gap-4">
      <h2 id={id} className="text-2xl font-semibold tracking-[-0.025em] text-ink sm:text-[1.75rem]">{title}</h2>
      {href && linkLabel && (
        <Link href={href} className="shrink-0 text-[15px] font-medium text-electric hover:text-electric-deep">{linkLabel}</Link>
      )}
    </div>
  );
}

export function Section({ id, children, className }: { id: string; children: ReactNode; className?: string }) {
  return <section aria-labelledby={id} className={className ?? "mt-20"}>{children}</section>;
}

import type { ReactNode } from "react";
import { Link } from "@/i18n/navigation";

export function AreaNav({ items, current }: { items: { href: string; label: string }[]; current: string }) {
  return (
    <nav aria-label="Account" className="-mb-px flex gap-6 overflow-x-auto border-b border-line">
      {items.map((item) => (
        <Link
          key={item.href}
          href={item.href}
          aria-current={item.href === current ? "page" : undefined}
          className="shrink-0 border-b-2 border-transparent pb-3 text-[15px] text-muted hover:text-ink aria-[current=page]:border-electric aria-[current=page]:font-medium aria-[current=page]:text-ink"
        >
          {item.label}
        </Link>
      ))}
    </nav>
  );
}

export function AreaShell({ title, nav, children }: { title: ReactNode; nav: ReactNode; children: ReactNode }) {
  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-semibold tracking-[-0.025em]">{title}</h1>
      <div className="mt-6">{nav}</div>
      <div className="mt-8">{children}</div>
    </div>
  );
}

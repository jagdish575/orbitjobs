"use client";

import { Link, usePathname } from "@/i18n/navigation";

const ITEMS = [
  { href: "/admin", label: "Overview" },
  { href: "/admin/agents", label: "Discovery agent" },
  { href: "/admin/agents/runs", label: "Runs" },
  { href: "/admin/agents/sources", label: "Sources" },
  { href: "/admin/ai", label: "AI provider" },
];

export function AdminNav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Admin" className="flex gap-1 overflow-x-auto lg:flex-col">
      <p className="mb-2 hidden px-3 text-xs font-semibold text-subtle lg:block">Admin</p>
      {ITEMS.map((item) => {
        const active = pathname === item.href;
        return (
          <Link key={item.href} href={item.href} aria-current={active ? "page" : undefined}
            className="shrink-0 rounded-md px-3 py-2 text-sm text-muted hover:bg-mist hover:text-ink aria-[current=page]:bg-navy aria-[current=page]:text-white">
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}

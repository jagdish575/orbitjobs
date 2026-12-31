"use client";

import { Link, usePathname } from "@/i18n/navigation";

/** Each link names the permission its pages need. Hiding a link is only a convenience: every
 *  admin route checks the permission on the server. */
const ITEMS: { href: string; label: string; permission: string }[] = [
  { href: "/admin", label: "Overview", permission: "overview.view" },
  { href: "/admin/jobs", label: "Jobs", permission: "jobs.moderate" },
  { href: "/admin/companies", label: "Companies", permission: "companies.manage" },
  { href: "/admin/users", label: "Users", permission: "users.manage" },
  { href: "/admin/email", label: "Email", permission: "email.view" },
  { href: "/admin/audit", label: "Audit log", permission: "audit.view" },
  { href: "/admin/agents", label: "Discovery agent", permission: "agent.control" },
  { href: "/admin/agents/runs", label: "Runs", permission: "agent.control" },
  { href: "/admin/agents/sources", label: "Sources", permission: "agent.control" },
  { href: "/admin/ai", label: "AI provider", permission: "ai.view" },
  { href: "/admin/system", label: "System", permission: "system.view" },
];

export function AdminNav({ permissions, email }: { permissions: string[]; email: string }) {
  const pathname = usePathname();
  const allowed = new Set(permissions);
  return (
    <nav aria-label="Admin" className="flex gap-1 overflow-x-auto lg:flex-col">
      <div className="mb-2 hidden px-3 lg:block">
        <p className="text-xs font-semibold text-subtle">Admin</p>
        <p className="mt-0.5 truncate text-xs text-muted" title={email}>{email}</p>
      </div>
      {ITEMS.filter((item) => allowed.has(item.permission)).map((item) => {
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

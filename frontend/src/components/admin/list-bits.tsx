import type { ReactNode } from "react";
import { buttonClass } from "@/components/ui/button";
import { controlClass } from "@/components/ui/field";
import { Link } from "@/i18n/navigation";
import { type AuditEntry, fmtTime, words } from "@/lib/admin";

export const inputClass = `${controlClass} h-10`;

export function FilterForm({ children }: { children: ReactNode }) {
  return (
    <form method="get" className="mb-5 flex flex-wrap items-end gap-3">
      {children}
      <button type="submit" className={buttonClass("secondary", "sm", "h-10")}>Filter</button>
    </form>
  );
}

export function Labelled({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <div className="min-w-40 flex-1">
      <label htmlFor={id} className="mb-1 block text-xs text-muted">{label}</label>
      {children}
    </div>
  );
}

export function Table({ head, children, minWidth = 720 }: { head: string[]; children: ReactNode; minWidth?: number }) {
  return (
    <div className="overflow-x-auto rounded-[var(--radius-panel)] ring-1 ring-line">
      <table className="w-full text-sm" style={{ minWidth }}>
        <thead className="bg-mist text-xs text-muted"><tr>{head.map((h) => <th key={h} className="px-3 py-2.5 text-start font-medium">{h}</th>)}</tr></thead>
        <tbody className="divide-y divide-line">{children}</tbody>
      </table>
    </div>
  );
}

export function Pager({ page, total, size, href }: { page: number; total: number; size: number; href: (p: number) => string }) {
  const pages = Math.max(1, Math.ceil(total / size));
  if (pages <= 1) return null;
  return (
    <nav aria-label="Pages" className="mt-4 flex justify-between text-sm">
      {page > 1 ? <Link href={href(page - 1)}>Previous</Link> : <span />}
      <span className="text-muted">Page {page} of {pages}</span>
      {page < pages ? <Link href={href(page + 1)}>Next</Link> : <span />}
    </nav>
  );
}

export function AuditRows({ items }: { items: AuditEntry[] }) {
  return (
    <Table head={["When", "Action", "By", "Target", "Details"]} minWidth={760}>
      {items.map((a, i) => (
        <tr key={a.id ?? i}>
          <td className="tabular whitespace-nowrap px-3 py-2 text-muted">{fmtTime(a.created_at)}</td>
          <td className="px-3 py-2 font-medium">{a.action}</td>
          <td className="px-3 py-2">{a.actor_email ?? (a.actor_id ? a.actor_id.slice(0, 8) : "system")}</td>
          <td className="px-3 py-2 text-muted">{a.target_type ? `${words(a.target_type)} ${a.target_id?.slice(0, 8) ?? ""}` : "—"}</td>
          <td className="px-3 py-2 text-xs text-muted">{Object.keys(a.details ?? {}).length ? Object.entries(a.details).map(([k, v]) => `${k}: ${typeof v === "string" ? v : JSON.stringify(v)}`).join(" · ") : "—"}</td>
        </tr>
      ))}
    </Table>
  );
}

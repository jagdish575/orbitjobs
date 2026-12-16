import type { ReactNode } from "react";

export function PageTitle({ children, sub }: { children: ReactNode; sub?: ReactNode }) {
  return (
    <div className="mb-6">
      <h1 className="text-2xl font-semibold tracking-[-0.02em]">{children}</h1>
      {sub && <p className="mt-1 text-sm text-muted">{sub}</p>}
    </div>
  );
}

export function Tiles({ items }: { items: [string, ReactNode, string?][] }) {
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-[var(--radius-panel)] bg-line ring-1 ring-line md:grid-cols-4">
      {items.map(([label, value, hint]) => (
        <div key={label} className="flex flex-col-reverse bg-white px-4 py-4">
          <dt className="mt-1 text-xs text-muted">{label}{hint && <span className="block text-subtle">{hint}</span>}</dt>
          <dd className="tabular text-2xl font-semibold text-navy">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-[var(--radius-panel)] p-5 ring-1 ring-line">
      <h2 className="mb-4 text-sm font-semibold">{title}</h2>
      {children}
    </section>
  );
}

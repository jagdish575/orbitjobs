import { SuppressionLift, TemplatePreview } from "@/components/admin/email-admin";
import { FilterForm, inputClass, Labelled, Pager, Table } from "@/components/admin/list-bits";
import { PageTitle } from "@/components/admin/ui";
import { Badge, EmptyState } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { fmtTime, words } from "@/lib/admin";
import { query, serverApi } from "@/lib/server-api";
import { routing } from "@/i18n/routing";

type Note = { id: string; email: string; kind: string; locale: string; status: string; attempts: number; last_error: string | null; created_at: string; sent_at: string | null };
type Suppression = { id: string; email: string; reason: string; created_at: string };
const TABS = [["notifications", "Sent and queued"], ["suppressions", "Blocked addresses"], ["templates", "Templates"]] as const;
const STATUSES = ["queued", "sent", "failed", "suppressed", "skipped"];
const TONE = { sent: "success", failed: "danger", suppressed: "warning", queued: "blue", skipped: "neutral" } as const;

export default async function AdminEmailPage({ searchParams }: { searchParams: Promise<{ tab?: string; status?: string; email?: string; kind?: string; page?: string }> }) {
  const sp = await searchParams;
  const tab = TABS.some(([t]) => t === sp.tab) ? sp.tab! : "notifications";
  const page = Math.max(1, Number(sp.page) || 1);
  return (
    <>
      <PageTitle>Email</PageTitle>
      <nav aria-label="Email sections" className="mb-5 flex gap-1 border-b border-line">
        {TABS.map(([t, label]) => (
          <Link key={t} href={`/admin/email?tab=${t}`} aria-current={tab === t ? "page" : undefined}
            className="-mb-px border-b-2 border-transparent px-3 py-2 text-sm text-muted hover:text-ink aria-[current=page]:border-electric aria-[current=page]:text-ink">{label}</Link>
        ))}
      </nav>
      {tab === "notifications" && <Notifications sp={sp} page={page} />}
      {tab === "suppressions" && <Suppressions email={sp.email} page={page} />}
      {tab === "templates" && <Templates />}
    </>
  );
}

async function Notifications({ sp, page }: { sp: { status?: string; email?: string; kind?: string }; page: number }) {
  const filters = { tab: "notifications", status: STATUSES.includes(sp.status ?? "") ? sp.status : undefined, email: sp.email, kind: sp.kind };
  const data = await serverApi<{ items: Note[]; total: number; page_size: number }>(`/admin/email/notifications${query({ status: filters.status, email: sp.email, kind: sp.kind, page })}`);
  return (
    <>
      <FilterForm>
        <input type="hidden" name="tab" value="notifications" />
        <Labelled id="email" label="Address"><input id="email" name="email" defaultValue={sp.email} className={inputClass} /></Labelled>
        <Labelled id="status" label="Status">
          <select id="status" name="status" defaultValue={filters.status ?? ""} className={inputClass}><option value="">Any</option>{STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}</select>
        </Labelled>
      </FilterForm>
      {data.items.length === 0 ? <EmptyState title="No emails match" /> : (
        <Table head={["Created", "To", "Type", "Status", "Attempts", "Error"]} minWidth={820}>
          {data.items.map((n) => (
            <tr key={n.id}>
              <td className="tabular whitespace-nowrap px-3 py-2 text-muted">{fmtTime(n.created_at)}</td>
              <td className="px-3 py-2">{n.email}</td>
              <td className="px-3 py-2">{words(n.kind)} <span className="text-xs text-muted">{n.locale}</span></td>
              <td className="px-3 py-2"><Badge tone={TONE[n.status as keyof typeof TONE] ?? "neutral"}>{n.status}</Badge></td>
              <td className="tabular px-3 py-2">{n.attempts}</td>
              <td className="px-3 py-2 text-xs text-muted">{n.last_error ?? "—"}</td>
            </tr>
          ))}
        </Table>
      )}
      <Pager page={page} total={data.total} size={data.page_size} href={(p) => `/admin/email${query({ ...filters, page: p })}`} />
    </>
  );
}

async function Suppressions({ email, page }: { email?: string; page: number }) {
  const data = await serverApi<{ items: Suppression[]; total: number; page_size: number }>(`/admin/email/suppressions${query({ email, page })}`);
  return (
    <>
      <p className="mb-4 text-sm text-muted">Addresses that bounced permanently or unsubscribed from everything. Allowing one again is recorded in the audit log.</p>
      <FilterForm>
        <input type="hidden" name="tab" value="suppressions" />
        <Labelled id="email" label="Address"><input id="email" name="email" defaultValue={email} className={inputClass} /></Labelled>
      </FilterForm>
      {data.items.length === 0 ? <EmptyState title="No blocked addresses" /> : (
        <Table head={["Address", "Reason", "Since", ""]} minWidth={640}>
          {data.items.map((s) => (
            <tr key={s.id}>
              <td className="px-3 py-2">{s.email}</td>
              <td className="px-3 py-2 text-muted">{s.reason}</td>
              <td className="tabular px-3 py-2 text-muted">{fmtTime(s.created_at)}</td>
              <td className="px-3 py-2 text-end"><SuppressionLift id={s.id} email={s.email} /></td>
            </tr>
          ))}
        </Table>
      )}
      <Pager page={page} total={data.total} size={data.page_size} href={(p) => `/admin/email${query({ tab: "suppressions", email, page: p })}`} />
    </>
  );
}

async function Templates() {
  const data = await serverApi<{ items: { kind: string; transactional: boolean }[] }>("/admin/email/templates");
  return (
    <>
      <p className="mb-4 text-sm text-muted">Previews use sample data. Templates are changed in the code, not here.</p>
      <TemplatePreview kinds={data.items.map((k) => k.kind)} locales={[...routing.locales]} />
    </>
  );
}

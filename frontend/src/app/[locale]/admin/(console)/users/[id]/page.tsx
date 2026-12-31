import { notFound } from "next/navigation";
import { AuditRows } from "@/components/admin/list-bits";
import { PageTitle, Panel } from "@/components/admin/ui";
import { UserEmailPrefs } from "@/components/admin/email-admin";
import { UserActions } from "@/components/admin/user-actions";
import { Link } from "@/i18n/navigation";
import { type AdminMe, type AdminUserDetail, fmtTime, words } from "@/lib/admin";
import { serverApi, serverApiOrNull } from "@/lib/server-api";

export default async function AdminUserPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[0-9a-f-]{36}$/i.test(id)) notFound();
  const [me, detail] = await Promise.all([serverApi<AdminMe>("/admin/me"), serverApiOrNull<AdminUserDetail>(`/admin/users/${id}`)]);
  if (!detail) notFound();
  const u = detail.user;
  const facts: [string, string][] = [
    ["Email", `${u.email}${u.email_verified ? "" : " (not verified)"}`],
    ["Roles", u.roles.map(words).join(", ") || "—"],
    ["Status", u.status],
    ["Authenticator", u.mfa_enabled ? "Set up" : "Not set up"],
    ["Language", u.preferred_locale ?? "—"],
    ["Joined", fmtTime(u.created_at)],
  ];
  return (
    <>
      <p className="mb-2 text-sm"><Link href="/admin/users" className="text-electric hover:underline">All users</Link></p>
      <PageTitle sub="Opening this page is recorded in the audit log.">{u.full_name || u.email}</PageTitle>
      <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
        <div className="space-y-6">
          <Panel title="Account">
            <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[9rem_1fr]">
              {facts.map(([k, v]) => <div key={k} className="contents"><dt className="text-muted">{k}</dt><dd className="break-words">{v}</dd></div>)}
              {detail.company && (
                <div className="contents"><dt className="text-muted">Company</dt><dd><Link href={`/admin/companies/${detail.company.id}`} className="text-electric hover:underline">{detail.company.name}</Link>{detail.company.is_owner ? " (owner)" : ""}</dd></div>
              )}
            </dl>
          </Panel>
          <Panel title="Audit history">
            {detail.audit.length === 0 ? <p className="text-sm text-muted">Nothing recorded.</p> : <AuditRows items={detail.audit} />}
            <p className="mt-3 text-xs text-subtle">Abuse reports are not part of JobOrbit yet; this is the account&apos;s audit trail.</p>
          </Panel>
        </div>
        <div className="space-y-6">
          <Panel title="Actions">
            <UserActions user={u} selfId={me.id} canManageAdmins={me.permissions.includes("admins.manage")} />
          </Panel>
          {u.status !== "deleted" && <Panel title="Email settings"><UserEmailPrefs userId={u.id} /></Panel>}
        </div>
      </div>
    </>
  );
}

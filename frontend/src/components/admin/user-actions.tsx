"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/misc";
import { useRouter } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";
import type { AdminUser } from "@/lib/admin";
import { ReasonBox, useAction } from "./reason-box";

type Props = { user: AdminUser; selfId: string; canManageAdmins: boolean };

/** Account actions. The server applies the same rules: nobody acts on themselves, super admins
 *  are managed with the command line, and admin rights need a super admin. */
export function UserActions({ user, selfId, canManageAdmins }: Props) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  const [open, setOpen] = useState<"suspend" | "delete" | null>(null);

  if (user.id === selfId) return <p className="text-sm text-muted">This is your account. Another administrator can change it.</p>;
  if (user.roles.includes("super_admin")) {
    return <p className="text-sm text-muted">Super administrators are managed with the command line, not from the console.</p>;
  }
  const isAdmin = user.roles.includes("admin");
  if (isAdmin && !canManageAdmins) return <p className="text-sm text-muted">Only a super administrator can change an administrator&apos;s account.</p>;
  if (user.status === "deleted") return <p className="text-sm text-muted">This account was deleted.</p>;

  async function act(action: string, json?: object) {
    const ok = await run(action, () => apiFetch(`/admin/users/${user.id}/${action}`, json ? { method: "POST", json } : { method: "POST" }));
    if (ok) {
      setOpen(null);
      router.refresh();
    }
  }

  return (
    <div className="space-y-3">
      {error && <Alert>{error}</Alert>}
      <div className="flex flex-wrap gap-2">
        {user.status === "active" && (
          <Button type="button" variant="secondary" size="sm" aria-expanded={open === "suspend"} onClick={() => setOpen(open === "suspend" ? null : "suspend")}>Suspend…</Button>
        )}
        {user.status === "suspended" && (
          <Button type="button" variant="secondary" size="sm" loading={busy === "reactivate"} onClick={() => act("reactivate")}>Reactivate</Button>
        )}
        {!user.email_verified && (
          <Button type="button" variant="secondary" size="sm" loading={busy === "verify-email"} onClick={() => act("verify-email")}>Mark email verified</Button>
        )}
        {canManageAdmins && !isAdmin && user.status === "active" && (
          <Button type="button" variant="secondary" size="sm" loading={busy === "grant-admin"} onClick={() => act("grant-admin")}>Make admin</Button>
        )}
        {canManageAdmins && isAdmin && (
          <>
            <Button type="button" variant="secondary" size="sm" loading={busy === "revoke-admin"} onClick={() => act("revoke-admin")}>Remove admin rights</Button>
            <Button type="button" variant="secondary" size="sm" loading={busy === "reset-mfa"} onClick={() => act("reset-mfa")}>Reset authenticator</Button>
          </>
        )}
        <Button type="button" variant="danger" size="sm" aria-expanded={open === "delete"} onClick={() => setOpen(open === "delete" ? null : "delete")}>Delete…</Button>
      </div>
      {open === "suspend" && (
        <ReasonBox submitLabel="Suspend account" busy={busy === "suspend"} onSubmit={(reason) => act("suspend", { reason })}>
          <p className="text-sm">They are signed out everywhere and cannot sign in until reactivated.</p>
        </ReasonBox>
      )}
      {open === "delete" && (
        <ReasonBox submitLabel="Delete account" busy={busy === "delete"} onSubmit={(reason) => act("delete", { reason })}>
          <p className="text-sm">This removes their name, email, profile and resumes, and cannot be undone. The audit history stays.</p>
        </ReasonBox>
      )}
    </div>
  );
}

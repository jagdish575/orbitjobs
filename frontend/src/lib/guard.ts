import "server-only";
import { redirect } from "@/i18n/navigation";
import { homeFor } from "./auth";
import type { AdminMe } from "./admin";
import { getMe, serverApiOrStatus } from "./server-api";
import type { Me } from "./types";

/** Server-side gate for role areas. The API enforces the same rules; this only routes people. */
export async function requireRole(role: "candidate" | "employer", locale: string, area: string): Promise<Me> {
  const me = await getMe();
  if (!me) return redirect({ href: `/login?next=${encodeURIComponent(area)}`, locale });
  if (!me.email_verified) return redirect({ href: "/onboarding", locale });
  if (!me.roles.includes(role)) return redirect({ href: homeFor(me), locale });
  return me;
}

/** The admin console needs a session from the admin sign-in (password + authenticator code).
 *  Anything else, including a normal sign-in by an administrator, goes to /admin/login. */
export async function requireAdminSession(locale: string): Promise<AdminMe> {
  const result = await serverApiOrStatus<AdminMe>("/admin/me");
  if (typeof result === "number") return redirect({ href: "/admin/login", locale });
  return result;
}

import "server-only";
import { redirect } from "@/i18n/navigation";
import { homeFor } from "./auth";
import { getMe } from "./server-api";
import type { Me } from "./types";

/** Server-side gate for role areas. The API enforces the same rules; this only routes people. */
export async function requireRole(role: "candidate" | "employer", locale: string, area: string): Promise<Me> {
  const me = await getMe();
  if (!me) return redirect({ href: `/login?next=${encodeURIComponent(area)}`, locale });
  if (!me.email_verified) return redirect({ href: "/onboarding", locale });
  if (!me.roles.includes(role)) return redirect({ href: homeFor(me), locale });
  return me;
}

export async function requireAdmin(locale: string): Promise<Me> {
  const me = await getMe();
  if (!me) return redirect({ href: "/login?next=/admin", locale });
  if (!me.roles.some((r) => r === "admin" || r === "super_admin")) return redirect({ href: homeFor(me), locale });
  return me;
}

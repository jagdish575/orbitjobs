import type { Me } from "./types";

/** Only same-site relative paths are allowed as post-login destinations. */
export function safeNext(next: string | null | undefined): string | null {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) return null;
  return next;
}

export function homeFor(me: Pick<Me, "roles" | "onboarding_complete" | "email_verified">): string {
  if (!me.email_verified || !me.onboarding_complete) return "/onboarding";
  return me.roles.includes("candidate") ? "/candidate/dashboard" : "/employer/dashboard";
}

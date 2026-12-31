import type { Metadata } from "next";
import { AdminLogin } from "@/components/admin/admin-login";
import { redirect } from "@/i18n/navigation";
import type { AdminMe } from "@/lib/admin";
import { serverApiOrStatus } from "@/lib/server-api";

export const metadata: Metadata = { title: "Admin sign-in", robots: { index: false, follow: false } };

export default async function AdminLoginPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  // Already in an admin session: straight to the console.
  const me = await serverApiOrStatus<AdminMe>("/admin/me");
  if (typeof me !== "number") redirect({ href: "/admin", locale });
  return (
    <div lang="en" dir="ltr" className="mx-auto w-full max-w-sm px-4 py-16">
      <AdminLogin />
    </div>
  );
}

import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AdminNav } from "@/components/admin/admin-nav";
import { requireAdminSession } from "@/lib/guard";

export const metadata: Metadata = { title: "Admin", robots: { index: false, follow: false } };

export default async function AdminLayout({ children, params }: { children: ReactNode; params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const admin = await requireAdminSession(locale);
  return (
    <div lang="en" dir="ltr" className="mx-auto grid max-w-7xl gap-8 px-4 py-8 sm:px-6 lg:grid-cols-[13rem_1fr]">
      <AdminNav permissions={admin.permissions} email={admin.email} />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

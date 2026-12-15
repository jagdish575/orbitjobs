import type { ReactNode } from "react";
import { requireRole } from "@/lib/guard";

export default async function EmployerLayout({ children, params }: { children: ReactNode; params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  await requireRole("employer", locale, "/employer/dashboard");
  return children;
}

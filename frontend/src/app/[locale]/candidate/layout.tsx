import type { ReactNode } from "react";
import { requireRole } from "@/lib/guard";

export default async function CandidateLayout({ children, params }: { children: ReactNode; params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  await requireRole("candidate", locale, "/candidate/dashboard");
  return children;
}

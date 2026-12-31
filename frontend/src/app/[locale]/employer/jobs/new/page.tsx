import { getTranslations, setRequestLocale } from "next-intl/server";
import { requireRole } from "@/lib/guard";
import { JobForm } from "@/components/employer/job-form";
import { AreaShell } from "@/components/profile/area-header";
import { EmployerNav } from "@/components/profile/candidate-nav";
import { serverApi } from "@/lib/server-api";
import type { Category } from "@/lib/types";

export default async function NewJobPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  await requireRole("employer", locale, "/employer/jobs/new");
  const t = await getTranslations("employerArea");
  const categories = await serverApi<Category[]>("/categories").catch(() => [] as Category[]);
  return (
    <AreaShell title={t("newTitle")} nav={<EmployerNav current="/employer/jobs" />}>
      <div className="max-w-2xl"><JobForm categories={categories} /></div>
    </AreaShell>
  );
}

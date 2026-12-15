import { getTranslations, setRequestLocale } from "next-intl/server";
import { Suspense } from "react";
import { AreaShell } from "@/components/profile/area-header";
import { AccountSettings } from "@/components/profile/account-settings";
import { CandidateNav } from "@/components/profile/candidate-nav";
import { getMe } from "@/lib/server-api";

export default async function SettingsPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("settings");
  const me = await getMe();
  return (
    <AreaShell title={t("title")} nav={<CandidateNav current="/candidate/settings" />}>
      <Suspense><AccountSettings email={me?.email ?? ""} /></Suspense>
    </AreaShell>
  );
}

import { getTranslations, setRequestLocale } from "next-intl/server";
import { Suspense } from "react";
import { NotificationSettings } from "@/components/candidate/notification-settings";
import { AreaShell } from "@/components/profile/area-header";
import { AccountSettings } from "@/components/profile/account-settings";
import { CandidateNav } from "@/components/profile/candidate-nav";
import type { Preferences } from "@/lib/candidate";
import { getMe, serverApi } from "@/lib/server-api";

export default async function SettingsPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("settings");
  const [me, prefs] = await Promise.all([getMe(), serverApi<Preferences>("/candidate/notifications")]);
  return (
    <AreaShell title={t("title")} nav={<CandidateNav current="/candidate/settings" />}>
      <div className="space-y-12">
        <NotificationSettings initial={prefs} />
        <Suspense><AccountSettings email={me?.email ?? ""} /></Suspense>
      </div>
    </AreaShell>
  );
}

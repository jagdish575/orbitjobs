import { getTranslations } from "next-intl/server";
import { AreaNav } from "./area-header";

export async function CandidateNav({ current }: { current: string }) {
  const t = await getTranslations("nav");
  return <AreaNav current={current} items={[{ href: "/candidate/dashboard", label: t("dashboard") }, { href: "/candidate/profile", label: t("profile") }, { href: "/candidate/settings", label: t("settings") }]} />;
}

export async function EmployerNav({ current }: { current: string }) {
  const t = await getTranslations("nav");
  const tc = await getTranslations("footer");
  return <AreaNav current={current} items={[{ href: "/employer/dashboard", label: t("dashboard") }, { href: "/employer/company", label: tc("company") }, { href: "/employer/settings", label: t("settings") }]} />;
}

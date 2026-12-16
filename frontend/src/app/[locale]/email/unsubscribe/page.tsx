import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { UnsubscribeConfirm } from "@/components/candidate/unsubscribe-confirm";

export const metadata: Metadata = { robots: { index: false, follow: false } };

type Props = { params: Promise<{ locale: string }>; searchParams: Promise<{ token?: string }> };

export default async function UnsubscribePage({ params, searchParams }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);
  const { token = "" } = await searchParams;
  const t = await getTranslations("unsubscribe");
  return (
    <div className="mx-auto max-w-lg px-4 py-16 sm:px-6">
      <h1 className="text-3xl font-semibold tracking-[-0.025em]">{t("title")}</h1>
      <div className="mt-6"><UnsubscribeConfirm token={token} /></div>
    </div>
  );
}

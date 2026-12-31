import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { AcceptInvite } from "@/components/employer/accept-invite";
import { Alert } from "@/components/ui/misc";
import { getMe } from "@/lib/server-api";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("employerArea");
  return { title: t("acceptTitle"), robots: { index: false, follow: false } };
}

export default async function AcceptInvitePage({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<{ token?: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("employerArea");
  const { token } = await searchParams;
  const me = await getMe();
  return (
    <div className="mx-auto max-w-md px-4 py-16">
      <h1 className="mb-4 text-2xl font-semibold tracking-[-0.02em]">{t("acceptTitle")}</h1>
      {token && /^[\w-]{10,200}$/.test(token) ? <AcceptInvite token={token} signedIn={!!me} /> : <Alert>{t("acceptInvalid")}</Alert>}
    </div>
  );
}

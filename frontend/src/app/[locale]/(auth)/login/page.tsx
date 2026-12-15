import { getTranslations, setRequestLocale } from "next-intl/server";
import { redirect } from "@/i18n/navigation";
import { homeFor, safeNext } from "@/lib/auth";
import { getMe } from "@/lib/server-api";
import { LoginForm } from "./login-form";

export async function generateMetadata() {
  const t = await getTranslations("auth");
  return { title: t("signIn") };
}

export default async function LoginPage({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<{ next?: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const { next } = await searchParams;
  const me = await getMe();
  if (me) redirect({ href: safeNext(next) ?? homeFor(me), locale });
  return <LoginForm next={safeNext(next)} />;
}

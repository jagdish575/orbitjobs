import { getTranslations, setRequestLocale } from "next-intl/server";
import { RegisterForm } from "./register-form";

export async function generateMetadata() {
  const t = await getTranslations("auth");
  return { title: t("registerTitle") };
}

export default async function RegisterPage({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<{ role?: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const { role } = await searchParams;
  return <RegisterForm initialRole={role === "employer" || role === "candidate" ? role : null} />;
}

import { getTranslations, setRequestLocale } from "next-intl/server";
import { SearchView } from "@/components/jobs/search-view";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const t = await getTranslations("jobs");
  return { title: t("title"), alternates: { canonical: `/${locale}/jobs` } };
}

export default async function JobsPage({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("jobs");
  return <SearchView raw={await searchParams} action="/jobs" title={t("title")} />;
}

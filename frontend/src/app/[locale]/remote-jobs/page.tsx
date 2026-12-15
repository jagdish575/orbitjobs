import { getTranslations, setRequestLocale } from "next-intl/server";
import { SearchView } from "@/components/jobs/search-view";

export async function generateMetadata() {
  const t = await getTranslations("jobs");
  return { title: t("remoteTitle") };
}

export default async function RemoteJobsPage({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("jobs");
  return <SearchView raw={await searchParams} action="/remote-jobs" title={t("remoteTitle")} intro={t("remoteIntro")} fixed={{ workplace: "remote" }} />;
}

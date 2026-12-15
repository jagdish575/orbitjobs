import { setRequestLocale } from "next-intl/server";
import { LegalPage } from "@/components/legal-page";
import { privacy } from "@/content/legal";

export const metadata = { title: privacy.title };

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale);
  return <LegalPage doc={privacy} />;
}

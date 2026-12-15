import { setRequestLocale } from "next-intl/server";
import { LegalPage } from "@/components/legal-page";
import { terms } from "@/content/legal";

export const metadata = { title: terms.title };

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale);
  return <LegalPage doc={terms} />;
}

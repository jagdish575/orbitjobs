import { setRequestLocale } from "next-intl/server";
import { LegalPage } from "@/components/legal-page";
import { cookies } from "@/content/legal";

export const metadata = { title: cookies.title };

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale);
  return <LegalPage doc={cookies} />;
}

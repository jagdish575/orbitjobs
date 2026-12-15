import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/ui/misc";
import { ContactForm } from "./contact-form";

export async function generateMetadata() {
  return { title: (await getTranslations("pages"))("contactTitle") };
}

export default async function ContactPage({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale);
  const t = await getTranslations("pages");
  return (
    <Container className="max-w-2xl py-14">
      <h1 className="text-3xl font-semibold tracking-[-0.025em]">{t("contactTitle")}</h1>
      <p className="mt-2 text-muted">{t("contactBody")}</p>
      <div className="mt-8"><ContactForm /></div>
    </Container>
  );
}

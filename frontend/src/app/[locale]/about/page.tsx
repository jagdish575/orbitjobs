import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/ui/misc";

export async function generateMetadata() {
  return { title: (await getTranslations("pages"))("aboutTitle") };
}

export default async function AboutPage({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale);
  const t = await getTranslations("pages");
  return (
    <Container className="max-w-3xl py-14">
      <h1 className="text-4xl font-semibold tracking-[-0.03em]">{t("aboutTitle")}</h1>
      <p className="mt-5 text-xl leading-8 text-muted">{t("aboutLead")}</p>
      <section className="mt-12">
        <h2 className="text-xl font-semibold">{t("aboutHowTitle")}</h2>
        <p className="mt-3 leading-7 text-ink/85">{t("aboutHowBody")}</p>
      </section>
      <section className="mt-10">
        <h2 className="text-xl font-semibold">{t("aboutRulesTitle")}</h2>
        <ul className="mt-3 list-disc space-y-2 ps-5 leading-7 text-ink/85">
          {(["aboutRule1", "aboutRule2", "aboutRule3", "aboutRule4"] as const).map((k) => <li key={k}>{t(k)}</li>)}
        </ul>
      </section>
      <section className="mt-10">
        <h2 className="text-xl font-semibold">{t("aboutAiTitle")}</h2>
        <p className="mt-3 leading-7 text-ink/85">{t("aboutAiBody")}</p>
      </section>
    </Container>
  );
}

import { getLocale, getTranslations } from "next-intl/server";
import { Alert, Container } from "@/components/ui/misc";
import { LEGAL_UPDATED, type LegalDoc } from "@/content/legal";
import { formatDate } from "@/lib/format";

export async function LegalPage({ doc }: { doc: LegalDoc }) {
  const t = await getTranslations("pages");
  const locale = await getLocale();
  return (
    <Container className="max-w-3xl py-14">
      {locale !== "en" && <div className="mb-6"><Alert tone="info">{t("legalEnglish")}</Alert></div>}
      <article lang="en">
        <h1 className="text-3xl font-semibold tracking-[-0.025em]">{doc.title}</h1>
        <p className="mt-2 text-sm text-subtle">{t("lastUpdated", { date: formatDate(LEGAL_UPDATED, locale) })}</p>
        {doc.sections.map((s) => (
          <section key={s.heading} className="mt-10">
            <h2 className="text-xl font-semibold">{s.heading}</h2>
            {s.paragraphs.map((p) => <p key={p} className="mt-3 leading-7 text-ink/85">{p}</p>)}
          </section>
        ))}
      </article>
    </Container>
  );
}

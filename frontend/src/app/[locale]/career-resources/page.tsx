import { getLocale, getTranslations, setRequestLocale } from "next-intl/server";
import { Alert, Container } from "@/components/ui/misc";
import { articles } from "@/content/resources";
import { Link } from "@/i18n/navigation";

export async function generateMetadata() {
  return { title: (await getTranslations("pages"))("resourcesTitle") };
}

export default async function ResourcesPage({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale);
  const t = await getTranslations("pages");
  const locale = await getLocale();
  return (
    <Container className="max-w-3xl py-14">
      <h1 className="text-3xl font-semibold tracking-[-0.025em]">{t("resourcesTitle")}</h1>
      <p className="mt-2 text-muted">{t("resourcesIntro")}</p>
      {locale !== "en" && <div className="mt-6"><Alert tone="info">{t("englishOnly")}</Alert></div>}
      <ul className="mt-8 divide-y divide-line" lang="en">
        {articles.map((a) => (
          <li key={a.slug} className="py-6">
            <Link href={`/career-resources/${a.slug}`} className="group block">
              <h2 className="text-xl font-semibold group-hover:text-electric">{a.title}</h2>
              <p className="mt-2 leading-7 text-muted">{a.summary}</p>
              <p className="mt-2 text-sm text-subtle" lang={locale}>{t("minutes", { count: a.readingMinutes })}</p>
            </Link>
          </li>
        ))}
      </ul>
    </Container>
  );
}

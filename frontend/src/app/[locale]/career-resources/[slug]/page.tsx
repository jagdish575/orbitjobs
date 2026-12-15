import { ArrowLeft } from "lucide-react";
import { notFound } from "next/navigation";
import { getLocale, getTranslations, setRequestLocale } from "next-intl/server";
import { Alert, Container } from "@/components/ui/misc";
import { articles, findArticle } from "@/content/resources";
import { Link } from "@/i18n/navigation";

type Props = { params: Promise<{ locale: string; slug: string }> };

export function generateStaticParams() {
  return articles.map((a) => ({ slug: a.slug }));
}

export async function generateMetadata({ params }: Props) {
  const a = findArticle((await params).slug);
  return a ? { title: a.title, description: a.summary } : {};
}

export default async function ArticlePage({ params }: Props) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const article = findArticle(slug);
  if (!article) notFound();
  const t = await getTranslations("pages");
  const active = await getLocale();
  return (
    <Container className="max-w-3xl py-14">
      <Link href="/career-resources" className="inline-flex items-center gap-1.5 text-sm text-muted hover:text-ink"><ArrowLeft className="size-4 rtl:rotate-180" aria-hidden />{t("resourcesTitle")}</Link>
      {active !== "en" && <div className="mt-6"><Alert tone="info">{t("englishOnly")}</Alert></div>}
      <article lang="en" dir="ltr" className="mt-6">
        <h1 className="text-4xl font-semibold leading-tight tracking-[-0.03em]">{article.title}</h1>
        <p className="mt-4 text-lg leading-8 text-muted">{article.summary}</p>
        {article.sections.map((s) => (
          <section key={s.heading} className="mt-10">
            <h2 className="text-xl font-semibold">{s.heading}</h2>
            {s.paragraphs.map((p) => <p key={p} className="mt-3 text-[16.5px] leading-8 text-ink/85">{p}</p>)}
          </section>
        ))}
      </article>
    </Container>
  );
}

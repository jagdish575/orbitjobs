import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import { serverApi } from "@/lib/server-api";
import type { Category } from "@/lib/types";

export async function generateMetadata() {
  return { title: (await getTranslations("categoriesPage"))("title") };
}

export default async function CategoriesPage({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale);
  const t = await getTranslations("categoriesPage");
  const th = await getTranslations("home");
  const tc = await getTranslations("categories");
  const categories = await serverApi<Category[]>("/categories").catch(() => [] as Category[]);
  return (
    <Container className="py-10">
      <h1 className="text-3xl font-semibold tracking-[-0.025em]">{t("title")}</h1>
      <p className="mt-2 text-muted">{t("intro")}</p>
      <ul className="mt-8 grid gap-x-8 sm:grid-cols-2 lg:grid-cols-3">
        {categories.map((c) => (
          <li key={c.slug} className="border-b border-line">
            <Link href={`/jobs?category=${c.slug}`} className="flex items-baseline justify-between gap-3 py-4 hover:text-electric">
              <span className="font-medium">{tc(c.slug)}</span>
              <span className="tabular text-sm text-subtle">{th("categoryCount", { count: c.active_jobs })}</span>
            </Link>
          </li>
        ))}
      </ul>
    </Container>
  );
}

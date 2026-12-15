import { getTranslations } from "next-intl/server";
import { buttonClass } from "@/components/ui/button";
import { Container } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";

export default async function NotFound() {
  const t = await getTranslations("errors");
  return (
    <Container className="py-24">
      <h1 className="text-3xl font-semibold tracking-tight">{t("notFoundTitle")}</h1>
      <p className="mt-3 max-w-prose text-muted">{t("notFoundBody")}</p>
      <Link href="/" className={buttonClass("primary", "md", "mt-8")}>{t("goHome")}</Link>
    </Container>
  );
}

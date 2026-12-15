import { getLocale, getMessages, getTranslations } from "next-intl/server";
import { Wordmark } from "@/components/brand";
import { Link } from "@/i18n/navigation";

export async function Footer() {
  const t = await getTranslations("footer");
  const nav = await getTranslations("nav");
  const locale = await getLocale();
  const messages = (await getMessages()) as { _meta?: { status?: string } };
  const machine = locale !== "en" && messages._meta?.status === "machine";

  const groups = [
    { title: t("product"), links: [["/jobs", nav("jobs")], ["/remote-jobs", nav("remote")], ["/companies", nav("companies")], ["/categories", nav("categories")]] },
    { title: t("company"), links: [["/about", t("about")], ["/contact", t("contact")], ["/career-resources", nav("resources")], ["/register?role=employer", t("forEmployers")]] },
    { title: t("legal"), links: [["/privacy-policy", t("privacy")], ["/terms", t("terms")], ["/cookies", t("cookies")]] },
  ];

  return (
    <footer className="mt-24 bg-navy text-white/80">
      <div className="mx-auto grid max-w-6xl gap-10 px-4 py-14 sm:px-6 md:grid-cols-[1.4fr_repeat(3,1fr)]">
        <div className="max-w-xs">
          <Wordmark className="text-white" />
          <p className="mt-4 text-sm leading-6">{t("tagline")}</p>
        </div>
        {groups.map((group) => (
          <div key={group.title}>
            <h2 className="text-sm font-semibold text-white">{group.title}</h2>
            <ul className="mt-4 space-y-2.5 text-sm">
              {group.links.map(([href, label]) => (
                <li key={href}><Link href={href} className="hover:text-white">{label}</Link></li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <div className="border-t border-white/10">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-6 text-xs text-white/60 sm:px-6 md:flex-row md:items-center md:justify-between">
          <p>{t("sources")}</p>
          <div className="flex flex-wrap items-center gap-4">
            {machine && <Link href="/contact" className="underline decoration-white/30 underline-offset-2 hover:text-white">{t("machineTranslated")}</Link>}
            <span>{t("rights", { year: new Date().getFullYear() })}</span>
          </div>
        </div>
      </div>
    </footer>
  );
}

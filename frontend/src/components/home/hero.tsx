import { MapPin, Search } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import type { Category, Stats } from "@/lib/types";
import { Orbit, orbitSatellites } from "./orbit";

export async function Hero({ stats, categories }: { stats: Stats | null; categories: Category[] }) {
  const t = await getTranslations("home");
  const tc = await getTranslations("categories");
  const locale = await getLocale();
  const field = "h-12 w-full bg-transparent ps-10 pe-3 text-[15px] text-ink placeholder:text-subtle focus:outline-none";

  return (
    <section className="relative overflow-hidden bg-navy text-white">
      <div
        className="pointer-events-none absolute inset-0 opacity-60"
        style={{ background: "radial-gradient(60rem 30rem at 85% 40%, rgb(37 99 255 / 0.28), transparent 60%)" }}
        aria-hidden
      />
      <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-4 py-16 sm:px-6 md:py-20 lg:grid-cols-[1.25fr_1fr]">
        <div>
          <h1 className="max-w-xl text-[2.6rem] font-semibold leading-[1.04] tracking-[-0.035em] sm:text-6xl">{t("heroTitle")}</h1>
          <p className="mt-6 max-w-lg text-[17px] leading-7 text-white/72">{t("heroBody")}</p>

          <form action={`/${locale}/jobs`} method="get" role="search" className="mt-9 max-w-2xl rounded-[14px] bg-white p-1.5 shadow-[0_20px_60px_-20px_rgb(0_0_0/0.5)]">
            <div className="flex flex-col sm:flex-row sm:items-center">
              <label className="relative flex-1">
                <span className="sr-only">{t("searchWhat")}</span>
                <Search className="pointer-events-none absolute start-3.5 top-1/2 size-4 -translate-y-1/2 text-subtle" aria-hidden />
                <input name="q" maxLength={200} placeholder={t("searchWhat")} className={field} />
              </label>
              <span className="mx-2 hidden h-6 w-px bg-line sm:block" aria-hidden />
              <label className="relative flex-1 border-t border-line sm:border-0">
                <span className="sr-only">{t("searchWhere")}</span>
                <MapPin className="pointer-events-none absolute start-3.5 top-1/2 size-4 -translate-y-1/2 text-subtle" aria-hidden />
                <input name="location" maxLength={120} placeholder={t("searchWhere")} className={field} />
              </label>
              <button type="submit" className="h-12 rounded-[10px] bg-electric px-6 text-[15px] font-medium text-white transition-colors hover:bg-electric-deep">
                {t("searchButton")}
              </button>
            </div>
          </form>
        </div>

        <div className="hidden md:block">
          <Orbit
            satellites={orbitSatellites(categories, (slug) => tc(slug))}
            centerLabel={t("orbitCenter", { count: stats?.active_jobs ?? 0 })}
          />
        </div>
      </div>
    </section>
  );
}

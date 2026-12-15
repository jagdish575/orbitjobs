import { getLocale, getTranslations } from "next-intl/server";
import { buttonClass } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/field";
import { Link } from "@/i18n/navigation";
import { countryOptions, CURRENCY_CODES } from "@/lib/countries";
import { EMPLOYMENT, WORKPLACE, type Filters } from "@/lib/filters";
import type { Category } from "@/lib/types";

/** Plain GET form: works without JavaScript and keeps filters in the URL. */
export async function FiltersForm({ filters, categories, action, fixedWorkplace }: { filters: Filters; categories: Category[]; action: string; fixedWorkplace?: string }) {
  const t = await getTranslations("jobs");
  const tj = await getTranslations("jobEnums");
  const tc = await getTranslations("categories");
  const locale = await getLocale();
  const label = "mb-1.5 block text-sm font-medium";

  return (
    <form action={`/${locale}${action}`} method="get" className="space-y-5" aria-label={t("filters")}>
      <div>
        <label className={label} htmlFor="f-q">{t("keywords")}</label>
        <Input id="f-q" name="q" defaultValue={filters.q} maxLength={200} />
      </div>
      <div>
        <label className={label} htmlFor="f-location">{t("location")}</label>
        <Input id="f-location" name="location" defaultValue={filters.location} maxLength={120} />
      </div>
      <div>
        <label className={label} htmlFor="f-country">{t("country")}</label>
        <Select id="f-country" name="country" defaultValue={filters.country ?? ""}>
          <option value="">{t("anyCountry")}</option>
          {countryOptions(locale).map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}
        </Select>
      </div>
      {!fixedWorkplace && (
        <div>
          <label className={label} htmlFor="f-workplace">{t("workplace")}</label>
          <Select id="f-workplace" name="workplace" defaultValue={filters.workplace ?? ""}>
            <option value="">{t("any")}</option>
            {WORKPLACE.map((w) => <option key={w} value={w}>{tj(`workplace.${w}`)}</option>)}
          </Select>
        </div>
      )}
      <div>
        <label className={label} htmlFor="f-employment">{t("employment")}</label>
        <Select id="f-employment" name="employment" defaultValue={filters.employment ?? ""}>
          <option value="">{t("any")}</option>
          {EMPLOYMENT.map((e) => <option key={e} value={e}>{tj(`employment.${e}`)}</option>)}
        </Select>
      </div>
      <div>
        <label className={label} htmlFor="f-category">{t("category")}</label>
        <Select id="f-category" name="category" defaultValue={filters.category ?? ""}>
          <option value="">{t("anyCategory")}</option>
          {categories.map((c) => <option key={c.slug} value={c.slug}>{tc(c.slug)}</option>)}
        </Select>
      </div>
      <div>
        <label className={label} htmlFor="f-posted">{t("posted")}</label>
        <Select id="f-posted" name="posted_within" defaultValue={filters.posted_within ?? ""}>
          <option value="">{t("postedAny")}</option>
          <option value="1">{t("posted1")}</option>
          <option value="7">{t("posted7")}</option>
          <option value="30">{t("posted30")}</option>
        </Select>
      </div>
      <div>
        <label className={label} htmlFor="f-exp">{t("experience")}</label>
        <Input id="f-exp" name="exp_min" inputMode="numeric" defaultValue={filters.exp_min} />
      </div>
      <div>
        <label className={label} htmlFor="f-salary">{t("salaryMin")}</label>
        <div className="flex gap-2">
          <Input id="f-salary" name="salary_min" inputMode="numeric" defaultValue={filters.salary_min} />
          <Select aria-label={t("salaryCurrency")} name="salary_currency" defaultValue={filters.salary_currency ?? "USD"} className="w-28">
            {CURRENCY_CODES.map((c) => <option key={c} value={c}>{c}</option>)}
          </Select>
        </div>
      </div>
      <div>
        <label className={label} htmlFor="f-sort">{t("sort")}</label>
        <Select id="f-sort" name="sort" defaultValue={filters.sort ?? "relevance"}>
          <option value="relevance">{t("sortRelevance")}</option>
          <option value="newest">{t("sortNewest")}</option>
          <option value="salary">{t("sortSalary")}</option>
        </Select>
      </div>
      <div className="flex items-center gap-3">
        <button type="submit" className={buttonClass("primary", "md", "flex-1")}>{t("apply")}</button>
        <Link href={action} className="text-sm font-medium text-electric hover:underline">{t("clear")}</Link>
      </div>
    </form>
  );
}

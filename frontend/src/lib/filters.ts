import { COUNTRY_CODES, CURRENCY_CODES } from "./countries";

export const WORKPLACE = ["onsite", "hybrid", "remote"] as const;
export const EMPLOYMENT = ["full_time", "part_time", "contract", "internship", "temporary"] as const;
export const SORTS = ["relevance", "newest", "salary"] as const;
export const POSTED = ["1", "7", "30"] as const;

export type Filters = Partial<Record<
  "q" | "location" | "country" | "company" | "skill" | "workplace" | "employment" | "exp_min" | "salary_min" | "salary_currency" | "posted_within" | "category" | "sort" | "page",
  string
>>;

const isInt = (v: string, max: number) => /^\d{1,9}$/.test(v) && Number(v) <= max;

/** Keep only filters the API understands, with valid values; mirrors backend JobSearchParams. */
export function parseFilters(raw: Record<string, string | string[] | undefined>): Filters {
  const get = (k: string) => {
    const v = raw[k];
    return (Array.isArray(v) ? v[0] : v)?.trim() ?? "";
  };
  const out: Filters = {};
  const text = (k: keyof Filters, max: number) => {
    const v = get(k);
    if (v) out[k] = v.slice(0, max);
  };
  text("q", 200);
  text("location", 120);
  text("company", 220);
  text("skill", 60);
  text("category", 80);
  const country = get("country").toUpperCase();
  if ((COUNTRY_CODES as readonly string[]).includes(country)) out.country = country;
  if ((WORKPLACE as readonly string[]).includes(get("workplace"))) out.workplace = get("workplace");
  if ((EMPLOYMENT as readonly string[]).includes(get("employment"))) out.employment = get("employment");
  if ((SORTS as readonly string[]).includes(get("sort")) && get("sort") !== "relevance") out.sort = get("sort");
  if ((POSTED as readonly string[]).includes(get("posted_within"))) out.posted_within = get("posted_within");
  if (isInt(get("exp_min"), 60)) out.exp_min = get("exp_min");
  const currency = get("salary_currency").toUpperCase();
  if (isInt(get("salary_min"), 100_000_000) && (CURRENCY_CODES as readonly string[]).includes(currency)) {
    out.salary_min = get("salary_min");
    out.salary_currency = currency;
  }
  if (isInt(get("page"), 500) && get("page") !== "1" && get("page") !== "0") out.page = get("page");
  return out;
}

export function filtersToQuery(filters: Filters, { resetPage = false } = {}): string {
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(filters)) {
    if (v && k !== "page") params.set(k, v);
  }
  if (resetPage) params.set("page", "1");
  else if (filters.page) params.set("page", filters.page);
  return params.toString();
}

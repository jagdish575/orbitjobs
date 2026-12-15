import type { Salary } from "./types";

export function formatDate(value: string | Date | null | undefined, locale: string): string {
  if (!value) return "";
  return new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(new Date(value));
}

export function formatNumber(value: number, locale: string): string {
  return new Intl.NumberFormat(locale).format(value);
}

/** "€50–60" style range in the job's own currency; null when nothing useful is known. */
export function formatSalaryRange(salary: Salary | null, locale: string): string | null {
  if (!salary || (salary.min == null && salary.max == null) || !salary.currency) return null;
  const fmt = new Intl.NumberFormat(locale, {
    style: "currency",
    currency: salary.currency,
    maximumFractionDigits: 0,
    notation: (salary.max ?? salary.min ?? 0) >= 100_000 ? "compact" : "standard",
  });
  if (salary.min != null && salary.max != null && salary.min !== salary.max) {
    return fmt.formatRange(salary.min, salary.max);
  }
  return fmt.format((salary.max ?? salary.min) as number);
}

export function countryName(code: string | null, locale: string): string | null {
  if (!code) return null;
  try {
    return new Intl.DisplayNames([locale], { type: "region" }).of(code) ?? code;
  } catch {
    return code;
  }
}

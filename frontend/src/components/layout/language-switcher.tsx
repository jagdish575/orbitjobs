"use client";

import { Languages } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useTransition } from "react";
import { usePathname, useRouter } from "@/i18n/navigation";
import { localeNames, locales, type Locale } from "@/i18n/locales";
import { apiFetch } from "@/lib/api";

export function LanguageSwitcher({ signedIn }: { signedIn: boolean }) {
  const t = useTranslations("language");
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  const search = useSearchParams();
  const [pending, startTransition] = useTransition();

  function change(next: Locale) {
    if (signedIn) apiFetch("/me", { method: "PATCH", json: { preferred_locale: next } }).catch(() => undefined);
    const qs = search.toString();
    startTransition(() => router.replace(qs ? `${pathname}?${qs}` : pathname, { locale: next }));
  }

  return (
    <label className="relative inline-flex items-center">
      <span className="sr-only">{t("change")}</span>
      <Languages className="pointer-events-none absolute start-2.5 size-4 text-subtle" aria-hidden />
      <select
        value={locale}
        disabled={pending}
        onChange={(e) => change(e.target.value as Locale)}
        className="h-9 w-[6.75rem] cursor-pointer sm:w-auto sm:max-w-[9.5rem] appearance-none rounded-[var(--radius-control)] bg-transparent ps-8 pe-3 text-sm text-muted ring-1 ring-inset ring-line hover:text-ink focus:outline-none focus:ring-2 focus:ring-electric"
      >
        {locales.map((code) => (
          <option key={code} value={code} lang={code}>{localeNames[code]}</option>
        ))}
      </select>
    </label>
  );
}

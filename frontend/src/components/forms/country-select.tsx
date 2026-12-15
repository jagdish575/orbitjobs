"use client";

import { useLocale, useTranslations } from "next-intl";
import { forwardRef, useMemo, type SelectHTMLAttributes } from "react";
import { Select } from "@/components/ui/field";
import { countryOptions } from "@/lib/countries";

export const CountrySelect = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(function CountrySelect(props, ref) {
  const locale = useLocale();
  const t = useTranslations("onboarding");
  const options = useMemo(() => countryOptions(locale), [locale]);
  return (
    <Select ref={ref} {...props}>
      <option value="">{t("chooseCountry")}</option>
      {options.map((o) => <option key={o.code} value={o.code}>{o.name}</option>)}
    </Select>
  );
});

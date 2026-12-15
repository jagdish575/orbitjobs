"use client";

import { useLocale, useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/field";
import { usePathname, useRouter } from "@/i18n/navigation";
import { localeNames, locales, type Locale } from "@/i18n/locales";
import { apiFetch } from "@/lib/api";
import { DeleteAccount } from "./delete-account";

function Row({ title, body, children }: { title: string; body?: string; children: React.ReactNode }) {
  return (
    <section className="grid gap-4 border-t border-line py-7 md:grid-cols-[1fr_1.3fr]">
      <div>
        <h2 className="font-semibold">{title}</h2>
        {body && <p className="mt-1 text-sm text-muted">{body}</p>}
      </div>
      <div>{children}</div>
    </section>
  );
}

export function AccountSettings({ email }: { email: string }) {
  const t = useTranslations("settings");
  const locale = useLocale() as Locale;
  const router = useRouter();
  const pathname = usePathname();
  const search = useSearchParams();
  const [pending, startTransition] = useTransition();
  const [resetSent, setResetSent] = useState(false);

  async function changeLanguage(next: Locale) {
    await apiFetch("/me", { method: "PATCH", json: { preferred_locale: next } });
    const qs = search.toString();
    startTransition(() => router.replace(qs ? `${pathname}?${qs}` : pathname, { locale: next }));
  }

  return (
    <div>
      <Row title={t("language")} body={t("languageHint")}>
        <Select aria-label={t("language")} value={locale} disabled={pending} onChange={(e) => changeLanguage(e.target.value as Locale)} className="max-w-xs">
          {locales.map((code) => <option key={code} value={code} lang={code}>{localeNames[code]}</option>)}
        </Select>
      </Row>
      <Row title={t("password")} body={t("passwordBody")}>
        {resetSent ? (
          <p role="status" className="text-sm font-medium text-success">{t("resetSent")}</p>
        ) : (
          <Button type="button" variant="secondary" onClick={async () => { await apiFetch("/auth/forgot-password", { json: { email } }); setResetSent(true); }}>
            {t("sendReset")}
          </Button>
        )}
      </Row>
      <Row title={t("danger")} body={t("dangerBody")}>
        <DeleteAccount />
      </Row>
    </div>
  );
}

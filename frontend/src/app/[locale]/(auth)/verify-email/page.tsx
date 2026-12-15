"use client";

import { useTranslations } from "next-intl";
import { Suspense } from "react";
import { TokenAction } from "@/components/forms/token-action";
import { buttonClass } from "@/components/ui/button";
import { Alert } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";

export default function VerifyEmailPage() {
  const t = useTranslations("auth");
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold tracking-[-0.02em]">{t("verifyTitle")}</h1>
      <Suspense>
        <TokenAction endpoint="/auth/verify-email">
          {(state) =>
            state === "working" ? (
              <p role="status" className="text-muted">{t("verifying")}</p>
            ) : state === "ok" ? (
              <>
                <Alert tone="success">{t("verified")}</Alert>
                <Link href="/onboarding" className={buttonClass("primary", "lg", "w-full")}>{t("continue")}</Link>
              </>
            ) : (
              <>
                <Alert>{t("linkInvalid")}</Alert>
                <Link href="/onboarding" className={buttonClass("secondary", "lg", "w-full")}>{t("requestNewLink")}</Link>
              </>
            )
          }
        </TokenAction>
      </Suspense>
    </div>
  );
}

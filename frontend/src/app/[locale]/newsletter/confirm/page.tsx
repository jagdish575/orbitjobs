"use client";

import { useTranslations } from "next-intl";
import { Suspense } from "react";
import { TokenAction } from "@/components/forms/token-action";
import { Alert, Container } from "@/components/ui/misc";

export default function NewsletterConfirmPage() {
  const t = useTranslations("auth");
  return (
    <Container className="max-w-xl py-20">
      <h1 className="text-2xl font-semibold tracking-[-0.02em]">{t("newsletterTitle")}</h1>
      <div className="mt-5">
        <Suspense>
          <TokenAction endpoint="/newsletter/confirm">
            {(state) =>
              state === "working" ? <p role="status" className="text-muted">{t("verifying")}</p> :
              state === "ok" ? <Alert tone="success">{t("newsletterConfirmed")}</Alert> : <Alert>{t("linkInvalid")}</Alert>
            }
          </TokenAction>
        </Suspense>
      </div>
    </Container>
  );
}

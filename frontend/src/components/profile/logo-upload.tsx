"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { CompanyLogo } from "@/components/jobs/job-row";
import type { EmployerProfile } from "@/lib/company";
import { ImageUpload } from "./image-upload";

export function LogoUpload({ name, initialUrl }: { name: string; initialUrl: string | null }) {
  const t = useTranslations("settings");
  const tp = useTranslations("profile");
  const [url, setUrl] = useState(initialUrl);
  return (
    <div className="flex items-center gap-4">
      <CompanyLogo name={name} url={url} size="size-16" />
      <ImageUpload<EmployerProfile> endpoint="/employer/company/logo" label={t("uploadLogo")} hint={tp("photoHint")} onUploaded={(p) => setUrl(p.company.logo_url)} />
    </div>
  );
}

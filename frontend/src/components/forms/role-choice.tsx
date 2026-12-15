"use client";

import { BriefcaseBusiness, Search } from "lucide-react";
import { useTranslations } from "next-intl";

export type RoleName = "candidate" | "employer";

export function RoleChoice({ onChoose }: { onChoose: (role: RoleName) => void }) {
  const t = useTranslations("auth");
  const options = [
    { role: "candidate" as const, icon: Search, title: t("roleCandidate"), body: t("roleCandidateBody") },
    { role: "employer" as const, icon: BriefcaseBusiness, title: t("roleEmployer"), body: t("roleEmployerBody") },
  ];
  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-[-0.02em]">{t("roleTitle")}</h1>
      <div className="mt-6 grid gap-3">
        {options.map((o) => (
          <button
            key={o.role}
            type="button"
            onClick={() => onChoose(o.role)}
            className="group flex items-start gap-4 rounded-[var(--radius-panel)] p-5 text-start ring-1 ring-line transition-[box-shadow,background-color] hover:bg-mist hover:ring-electric focus-visible:ring-2 focus-visible:ring-electric"
          >
            <span className="grid size-10 shrink-0 place-items-center rounded-full bg-navy text-white">
              <o.icon className="size-5" aria-hidden />
            </span>
            <span>
              <span className="block font-semibold">{o.title}</span>
              <span className="mt-1 block text-sm text-muted">{o.body}</span>
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}

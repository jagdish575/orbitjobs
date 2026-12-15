"use client";

import { X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useState } from "react";
import { controlClass } from "@/components/ui/field";

type Props = { label: string; values: string[]; onChange: (values: string[]) => void; hint?: string; max?: number; transform?: (v: string) => string };

export function TagInput({ label, values, onChange, hint, max = 50, transform = (v) => v }: Props) {
  const t = useTranslations("profile");
  const id = useId();
  const [draft, setDraft] = useState("");

  function commit() {
    const value = transform(draft.replace(/\s+/g, " ").trim()).slice(0, 60);
    setDraft("");
    if (!value || values.length >= max || values.some((v) => v.toLowerCase() === value.toLowerCase())) return;
    onChange([...values, value]);
  }

  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-medium">{label}</label>
      <div className={`${controlClass} flex min-h-11 flex-wrap items-center gap-1.5 py-1.5`}>
        {values.map((v) => (
          <span key={v} className="inline-flex items-center gap-1 rounded-full bg-mist py-0.5 ps-2.5 pe-1 text-sm">
            {v}
            <button type="button" onClick={() => onChange(values.filter((x) => x !== v))} aria-label={t("removeTag", { tag: v })} className="rounded-full p-0.5 text-subtle hover:bg-line hover:text-ink">
              <X className="size-3.5" aria-hidden />
            </button>
          </span>
        ))}
        <input
          id={id}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === ",") {
              e.preventDefault();
              commit();
            } else if (e.key === "Backspace" && !draft && values.length) {
              onChange(values.slice(0, -1));
            }
          }}
          onBlur={commit}
          className="min-w-32 flex-1 bg-transparent py-1 text-[15px] outline-none"
        />
      </div>
      {hint && <p className="text-xs text-subtle">{hint}</p>}
    </div>
  );
}

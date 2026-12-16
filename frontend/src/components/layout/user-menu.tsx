"use client";

import { ChevronDown } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";
import { Link, useRouter } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";

export function UserMenu({ name, dashboard, roles }: { name: string; dashboard: string; roles: string[] }) {
  const t = useTranslations("nav");
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const router = useRouter();
  const base = dashboard.startsWith("/employer") ? "/employer" : "/candidate";

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  async function signOut() {
    await apiFetch("/auth/logout", { method: "POST" }).catch(() => undefined);
    router.push("/");
    router.refresh();
  }

  const initials = name.split(/\s+/).map((p) => p[0]).slice(0, 2).join("").toUpperCase();
  const item = "block w-full rounded-md px-3 py-2 text-start text-sm text-ink hover:bg-mist";

  return (
    <div ref={ref} className="relative hidden sm:block">
      <button type="button" onClick={() => setOpen((v) => !v)} aria-expanded={open} aria-haspopup="menu" className="flex items-center gap-2 rounded-full py-1 ps-1 pe-2 ring-1 ring-inset ring-line hover:bg-mist">
        <span className="grid size-7 place-items-center rounded-full bg-navy text-xs font-semibold text-white">{initials}</span>
        <ChevronDown className="size-4 text-subtle" aria-hidden />
      </button>
      {open && (
        <div role="menu" className="absolute end-0 mt-2 w-56 rounded-[var(--radius-panel)] border border-line bg-white p-1.5 shadow-[var(--shadow-lift)]">
          <p className="truncate px-3 py-2 text-sm font-medium">{name}</p>
          <Link role="menuitem" href={dashboard} className={item} onClick={() => setOpen(false)}>{t("dashboard")}</Link>
          {roles.includes("candidate") && <Link role="menuitem" href="/candidate/profile" className={item} onClick={() => setOpen(false)}>{t("profile")}</Link>}
          {roles.some((r) => r === "admin" || r === "super_admin") && <Link role="menuitem" href="/admin" className={item} onClick={() => setOpen(false)}>Admin</Link>}
          <Link role="menuitem" href={`${base}/settings`} className={item} onClick={() => setOpen(false)}>{t("settings")}</Link>
          <button role="menuitem" type="button" onClick={signOut} className={item}>{t("signOut")}</button>
        </div>
      )}
    </div>
  );
}

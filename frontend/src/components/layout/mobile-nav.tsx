"use client";

import { Menu, X } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Link, usePathname } from "@/i18n/navigation";
import { buttonClass } from "@/components/ui/button";

type NavLink = { href: string; label: string };

export function MobileNav({ links, signedIn, dashboard }: { links: NavLink[]; signedIn: boolean; dashboard: string }) {
  const t = useTranslations("nav");
  const pathname = usePathname();
  // The menu belongs to the page it was opened on, so navigating closes it.
  const [openOn, setOpenOn] = useState<string | null>(null);
  const open = openOn === pathname;
  const setOpen = (value: boolean) => setOpenOn(value ? pathname : null);
  const reduce = useReducedMotion();
  useEffect(() => {
    document.body.style.overflow = open ? "hidden" : "";
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpenOn(null);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <div className="lg:hidden">
      <button type="button" onClick={() => setOpen(true)} className={buttonClass("ghost", "sm", "px-2")} aria-label={t("openMenu")} aria-expanded={open}>
        <Menu className="size-5" aria-hidden />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div
            className="fixed inset-0 z-50 flex flex-col bg-white"
            initial={reduce ? { opacity: 0 } : { opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18, ease: [0.2, 0, 0, 1] }}
            role="dialog"
            aria-modal="true"
          >
            <div className="flex h-16 items-center justify-end border-b border-line px-4">
              <button type="button" onClick={() => setOpen(false)} className={buttonClass("ghost", "sm", "px-2")} aria-label={t("closeMenu")}>
                <X className="size-5" aria-hidden />
              </button>
            </div>
            <nav className="flex flex-col px-4 py-4" aria-label="Mobile">
              {links.map((link) => (
                <Link key={link.href} href={link.href} className="border-b border-line py-4 text-lg font-medium text-ink">{link.label}</Link>
              ))}
            </nav>
            <div className="mt-auto grid gap-2 border-t border-line p-4">
              {signedIn ? (
                <Link href={dashboard} className={buttonClass("primary", "lg")}>{t("dashboard")}</Link>
              ) : (
                <>
                  <Link href="/register" className={buttonClass("primary", "lg")}>{t("signUp")}</Link>
                  <Link href="/login" className={buttonClass("secondary", "lg")}>{t("signIn")}</Link>
                </>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { Wordmark } from "@/components/brand";
import { buttonClass } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { getMe } from "@/lib/server-api";
import { LanguageSwitcher } from "./language-switcher";
import { MobileNav } from "./mobile-nav";
import { UserMenu } from "./user-menu";

export async function Navbar() {
  const t = await getTranslations("nav");
  const me = await getMe();
  const links = [
    { href: "/jobs", label: t("jobs") },
    { href: "/remote-jobs", label: t("remote") },
    { href: "/companies", label: t("companies") },
    { href: "/categories", label: t("categories") },
    { href: "/career-resources", label: t("resources") },
  ];
  const dashboard = me?.roles.includes("employer") && !me.roles.includes("candidate") ? "/employer/dashboard" : "/candidate/dashboard";

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-white/90 backdrop-blur supports-[backdrop-filter]:bg-white/75">
      <div className="mx-auto flex h-16 max-w-6xl items-center gap-3 px-4 sm:gap-6 sm:px-6">
        <Link href="/" aria-label={t("home")} className="shrink-0 text-navy">
          <Wordmark />
        </Link>
        <nav className="hidden items-center gap-1 lg:flex" aria-label="Main">
          {links.map((link) => (
            <Link key={link.href} href={link.href} className="rounded-md px-3 py-2 text-[15px] text-muted transition-colors hover:text-ink">
              {link.label}
            </Link>
          ))}
        </nav>
        <div className="ms-auto flex min-w-0 items-center gap-1.5 sm:gap-2">
          <Suspense fallback={<span className="h-9 w-24" />}>
            <LanguageSwitcher signedIn={!!me} />
          </Suspense>
          {me ? (
            <UserMenu name={me.full_name} dashboard={dashboard} roles={me.roles} />
          ) : (
            <div className="hidden items-center gap-2 sm:flex">
              <Link href="/login" className={buttonClass("ghost", "sm")}>{t("signIn")}</Link>
              <Link href="/register" className={buttonClass("primary", "sm")}>{t("signUp")}</Link>
            </div>
          )}
          <MobileNav links={links} signedIn={!!me} dashboard={dashboard} />
        </div>
      </div>
    </header>
  );
}

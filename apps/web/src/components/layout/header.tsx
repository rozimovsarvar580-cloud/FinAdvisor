"use client";

import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { signOut, useSession } from "next-auth/react";
import { useLocale, useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Link } from "@/i18n/navigation";
import { isProductRoutePath } from "@/lib/product-route";
import { LocaleSwitcher } from "./locale-switcher";
import { ThemeToggle } from "./theme-toggle";

const navLinkClassName =
  "relative inline-flex rounded-sm py-1 text-sm font-medium text-muted-foreground transition-colors after:absolute after:inset-x-0 after:-bottom-0.5 after:h-0.5 after:origin-left after:scale-x-0 after:rounded-full after:bg-primary after:transition-transform after:duration-200 hover:text-primary hover:after:scale-x-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background focus-visible:after:scale-x-100 motion-reduce:after:transition-none";

const menuLinkClassName =
  "flex w-full items-center rounded-lg px-3 py-2.5 text-sm font-medium text-foreground transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

const toolItems = [
  { key: "businessPlan", href: "/app/finadvisor" },
  { key: "calculators", href: "/calculators" },
  { key: "whatIf", href: "/app/tools/what-if" },
  { key: "analyzer", href: "/app/tools/plan-analysis" },
  { key: "chat", href: "/app/tools/ai-chat" },
  { key: "advisorHub", href: "/app/tools/advisor-hub" },
  { key: "reports", href: "/app/reports" },
  { key: "investorMarketplace", href: "/investors" },
  { key: "desktopAgent", href: "/desktop-agent" }
] as const;

export function Header() {
  const t = useTranslations("nav");
  const toolLabels = useTranslations("finadvisor");
  const roleMessages = useTranslations("auth.roles");
  const common = useTranslations("routeCopy.common");
  const pathname = usePathname();
  const locale = useLocale();
  const { data: session, status } = useSession();
  const [scrolled, setScrolled] = useState(false);
  const [scrollProgress, setScrollProgress] = useState(0);
  const [menuOpen, setMenuOpen] = useState(false);
  const [toolsOpen, setToolsOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [signOutError, setSignOutError] = useState(false);
  const toolsRef = useRef<HTMLDivElement>(null);
  const profileRef = useRef<HTMLDivElement>(null);
  const isProductRoute = isProductRoutePath(pathname);
  const links = [
    { href: "/#features", label: t("features") },
    { href: "/business", label: t("business") },
    { href: "/pricing", label: t("pricing") },
    { href: "/about", label: t("about") }
  ];

  useEffect(() => {
    if (isProductRoute) return;

    const updateScroll = () => {
      setScrolled(window.scrollY > 8);
      const scrollable =
        document.documentElement.scrollHeight - window.innerHeight;
      setScrollProgress(
        scrollable > 0
          ? Math.min(100, Math.max(0, (window.scrollY / scrollable) * 100))
          : 0
      );
    };
    updateScroll();
    window.addEventListener("scroll", updateScroll, { passive: true });
    window.addEventListener("resize", updateScroll);
    return () => {
      window.removeEventListener("scroll", updateScroll);
      window.removeEventListener("resize", updateScroll);
    };
  }, [isProductRoute]);

  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setMenuOpen(false);
      setToolsOpen(false);
      setProfileOpen(false);
      const activeElement = document.activeElement;
      const mobileNavigation = document.getElementById("mobile-navigation");
      if (menuOpen || mobileNavigation?.contains(activeElement)) {
        document.getElementById("mobile-menu-toggle")?.focus();
      } else if (toolsOpen || toolsRef.current?.contains(activeElement)) {
        toolsRef.current?.querySelector("button")?.focus();
      } else if (profileOpen || profileRef.current?.contains(activeElement)) {
        profileRef.current?.querySelector("button")?.focus();
      }
    };
    const closeOnOutsideClick = (event: PointerEvent) => {
      if (
        event.target instanceof Node &&
        !toolsRef.current?.contains(event.target)
      ) {
        setToolsOpen(false);
      }
      if (
        event.target instanceof Node &&
        !profileRef.current?.contains(event.target)
      ) {
        setProfileOpen(false);
      }
    };
    window.addEventListener("keydown", closeOnEscape);
    document.addEventListener("pointerdown", closeOnOutsideClick);
    return () => {
      window.removeEventListener("keydown", closeOnEscape);
      document.removeEventListener("pointerdown", closeOnOutsideClick);
    };
  }, [menuOpen, profileOpen, toolsOpen]);

  async function handleSignOut() {
    setSignOutError(false);
    try {
      const response = await fetch("/api/auth/logout", { method: "POST" });
      if (!response.ok) {
        setSignOutError(true);
        return;
      }
      await signOut({ redirect: false });
      window.location.href = `/${locale}/login`;
    } catch (error) {
      if (!(error instanceof TypeError)) throw error;
      setSignOutError(true);
    }
  }

  const avatarLabel =
    session?.user.name?.trim().charAt(0).toLocaleUpperCase() ||
    session?.user.email?.trim().charAt(0).toLocaleUpperCase() ||
    "?";

  function renderToolsMenu() {
    return (
      <div
        className="relative"
        onBlur={(event) => {
          if (
            !(event.relatedTarget instanceof Node) ||
            !event.currentTarget.contains(event.relatedTarget)
          ) {
            setToolsOpen(false);
          }
        }}
        onMouseEnter={() => setToolsOpen(true)}
        onMouseLeave={() => setToolsOpen(false)}
        ref={toolsRef}
      >
        <button
          aria-expanded={toolsOpen}
          aria-haspopup="true"
          aria-label={t("tools")}
          className={`${navLinkClassName} gap-1`}
          data-testid="tools-menu-toggle"
          onClick={() => setToolsOpen((open) => !open)}
          type="button"
        >
          {t("tools")}
          <Icon className="size-4" name="chevronDown" />
        </button>
        {toolsOpen ? (
          <nav
            aria-label={t("toolsNavigation")}
            className="absolute right-0 top-full z-50 mt-3 max-h-[min(70vh,34rem)] w-72 overflow-y-auto rounded-2xl border border-border bg-popover p-2 shadow-xl"
            data-testid="tools-menu"
          >
            {toolItems.map((item) => (
              <Link
                className={menuLinkClassName}
                href={item.href}
                key={item.key}
                onClick={() => setToolsOpen(false)}
              >
                {toolLabels(`tabs.${item.key}`)}
              </Link>
            ))}
          </nav>
        ) : null}
      </div>
    );
  }

  function renderProfileMenu() {
    if (status !== "authenticated" || !session?.user) {
      return (
        <div className="hidden items-center gap-2 lg:flex">
          <Button asChild variant="ghost">
            <Link href="/login">{t("login")}</Link>
          </Button>
          <Button asChild>
            <Link href="/signup">{t("signup")}</Link>
          </Button>
        </div>
      );
    }

    return (
      <div
        className="relative"
        onBlur={(event) => {
          if (
            !(event.relatedTarget instanceof Node) ||
            !event.currentTarget.contains(event.relatedTarget)
          ) {
            setProfileOpen(false);
          }
        }}
        onMouseEnter={() => setProfileOpen(true)}
        onMouseLeave={() => setProfileOpen(false)}
        ref={profileRef}
      >
        <button
          aria-expanded={profileOpen}
          aria-haspopup="true"
          aria-label={t("account")}
          className="flex size-10 items-center justify-center rounded-full border border-primary/30 bg-primary/10 text-sm font-semibold text-primary transition-colors hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:opacity-50 max-[240px]:size-8"
          data-testid="profile-menu-toggle"
          onClick={() => setProfileOpen((open) => !open)}
          type="button"
        >
          {avatarLabel}
        </button>
        {profileOpen ? (
          <div
            aria-label={t("accountNavigation")}
            className="absolute right-0 top-full z-50 mt-3 w-72 rounded-2xl border border-border bg-popover p-3 shadow-xl"
            data-testid="profile-menu"
            role="region"
          >
            <div className="border-b border-border px-3 pb-3">
              <p className="truncate text-sm font-semibold text-foreground">
                {session.user.name || session.user.email || t("account")}
              </p>
              {session.user.email ? (
                <p className="mt-1 truncate text-xs text-muted-foreground">
                  {session.user.email}
                </p>
              ) : null}
              {session.user.role ? (
                <p className="mt-2 text-xs text-muted-foreground">
                  {roleMessages(session.user.role)}
                </p>
              ) : null}
            </div>
            <div className="space-y-1 pt-2">
              <Link
                className={menuLinkClassName}
                href="/dashboard/settings"
                onClick={() => setProfileOpen(false)}
              >
                {t("profile")}
              </Link>
              <Link
                className={menuLinkClassName}
                href="/app/billing"
                onClick={() => setProfileOpen(false)}
              >
                {t("billing")}
              </Link>
              <button
                className={`${menuLinkClassName} text-left text-destructive`}
                onClick={() => void handleSignOut()}
                type="button"
              >
                {t("signOut")}
              </button>
              {signOutError ? (
                <p className="px-3 py-1 text-xs text-destructive" role="alert">
                  {t("signOutFailed")}
                </p>
              ) : null}
            </div>
          </div>
        ) : null}
      </div>
    );
  }

  return (
    <>
      {!isProductRoute ? (
        <div
          aria-hidden="true"
          className="fixed inset-x-0 top-0 z-50 h-0.5"
          data-testid="scroll-progress"
        >
          <div
            className="h-full bg-primary transition-[width] duration-150"
            style={{ width: `${scrollProgress}%` }}
          />
        </div>
      ) : null}
      <header
        className={`app-header sticky top-0 z-40 border-b border-border/70 transition-colors max-[240px]:h-12 ${
          scrolled && !isProductRoute
            ? "bg-background/85 shadow-sm backdrop-blur-xl"
            : "bg-background"
        }`}
      >
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-page max-[240px]:h-12 max-[240px]:gap-1 max-[240px]:px-2">
          <Link
            aria-label="FinAdvisor"
            className="shrink-0 text-xl font-bold tracking-tight text-foreground max-[240px]:text-sm"
            href="/"
            onClick={() => setMenuOpen(false)}
          >
            FinAdvisor
          </Link>

          <nav
            aria-label={t(isProductRoute ? "productNavigation" : "primaryNavigation")}
            className="hidden items-center gap-5 lg:flex"
          >
            {isProductRoute ? (
              <>
                <Link className={navLinkClassName} href="/app">
                  {t("appHome")}
                </Link>
                <Link className={navLinkClassName} href="/plans">
                  {common("plans")}
                </Link>
                <Link className={navLinkClassName} href="/app/team">
                  {common("team")}
                </Link>
              </>
            ) : (
              links.map((link) => (
                <Link
                  className={navLinkClassName}
                  href={link.href}
                  key={link.href}
                >
                  {link.label}
                </Link>
              ))
            )}
            {renderToolsMenu()}
          </nav>

          <div className="flex items-center gap-1.5">
            <div className="hidden items-center gap-1.5 sm:flex">
              <LocaleSwitcher />
              <ThemeToggle testId="theme-toggle" />
            </div>
            {renderProfileMenu()}
            <Button
              id="mobile-menu-toggle"
              aria-expanded={menuOpen}
              aria-controls="mobile-navigation"
              aria-label={menuOpen ? t("closeMenu") : t("openMenu")}
              className="max-[240px]:size-8 lg:hidden"
              data-testid="mobile-menu-toggle"
              onClick={() => setMenuOpen((open) => !open)}
              size="icon"
              variant="outline"
            >
              <Icon
                className="h-5 w-5"
                name={menuOpen ? "close" : "menu"}
              />
            </Button>
          </div>
        </div>

        <nav
          id="mobile-navigation"
          aria-label={t("mobileNavigation")}
          className={`absolute inset-x-0 top-16 max-h-[calc(100vh-4rem)] overflow-y-auto border-b border-border bg-background p-5 shadow-lg max-[240px]:top-12 lg:hidden ${
            menuOpen ? "" : "hidden"
          }`}
          hidden={!menuOpen}
        >
          <div className="mx-auto flex max-w-7xl flex-col gap-4">
            {isProductRoute ? (
              <>
                <Link
                  className={navLinkClassName}
                  href="/app"
                  onClick={() => setMenuOpen(false)}
                >
                  {t("appHome")}
                </Link>
                <Link
                  className={navLinkClassName}
                  href="/plans"
                  onClick={() => setMenuOpen(false)}
                >
                  {common("plans")}
                </Link>
                <Link
                  className={navLinkClassName}
                  href="/app/team"
                  onClick={() => setMenuOpen(false)}
                >
                  {common("team")}
                </Link>
              </>
            ) : (
              links.map((link) => (
                <Link
                  className={navLinkClassName}
                  href={link.href}
                  key={link.href}
                  onClick={() => setMenuOpen(false)}
                >
                  {link.label}
                </Link>
              ))
            )}
            <p className="border-t border-border pt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {t("tools")}
            </p>
            {toolItems.map((item) => (
              <Link
                className={menuLinkClassName}
                href={item.href}
                key={item.key}
                onClick={() => setMenuOpen(false)}
              >
                {toolLabels(`tabs.${item.key}`)}
              </Link>
            ))}
            <div className="flex items-center gap-3 border-t border-border pt-4 sm:hidden">
              <LocaleSwitcher />
              <ThemeToggle />
            </div>
            {status !== "authenticated" ? (
              <div className="flex gap-2 border-t border-border pt-4 lg:hidden">
                <Button asChild className="flex-1" variant="outline">
                  <Link href="/login" onClick={() => setMenuOpen(false)}>
                    {t("login")}
                  </Link>
                </Button>
                <Button asChild className="flex-1">
                  <Link href="/signup" onClick={() => setMenuOpen(false)}>
                    {t("signup")}
                  </Link>
                </Button>
              </div>
            ) : null}
          </div>
        </nav>
      </header>
    </>
  );
}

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
  { key: "finadvisor", href: "/app/finadvisor", icon: "sparkles" },
  { key: "desktopAgent", href: "/desktop-agent", icon: "download" }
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
  const isWorkspaceLayout = isProductRoute;
  const isFinAdvisorActive =
    pathname?.replace(/\/+$/, "").endsWith("/app/finadvisor") ?? false;
  const isDesktopAgentActive =
    pathname?.replace(/\/+$/, "").endsWith("/desktop-agent") ?? false;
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
            className="absolute right-0 top-full z-50 mt-3 max-h-[min(70vh,34rem)] w-80 overflow-y-auto rounded-2xl border border-primary/20 bg-popover p-2 shadow-2xl"
            data-testid="tools-menu"
          >
            {toolItems.map((item) => (
              <Link
                className={`${menuLinkClassName} gap-3`}
                href={item.href}
                key={item.key}
                onClick={() => setToolsOpen(false)}
              >
                <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <Icon
                    className="size-4"
                    name={item.icon}
                  />
                </span>
                <span>{toolLabels(`tabs.${item.key}`)}</span>
              </Link>
            ))}
          </nav>
        ) : null}
      </div>
    );
  }

  function renderProfileMenu(sidebar = false) {
    if (status !== "authenticated" || !session?.user) {
      return (
        <div
          className={`items-center gap-2 ${
            sidebar
              ? "flex w-full flex-col"
              : isWorkspaceLayout
                ? "flex"
                : "hidden lg:flex"
          }`}
        >
          <Button
            asChild
            className={sidebar ? "w-full justify-start" : ""}
            variant="ghost"
          >
            <Link href="/login">{t("login")}</Link>
          </Button>
          <Button
            asChild
            className={sidebar ? "hidden w-full justify-start sm:inline-flex" : "hidden"}
          >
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
          className={`flex items-center justify-center border border-primary/30 bg-primary/10 text-sm font-semibold text-primary transition-colors hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:opacity-50 ${
            sidebar
              ? "min-h-11 w-full justify-start gap-3 rounded-xl px-2"
              : "size-10 rounded-full max-[240px]:size-8"
          }`}
          data-testid="profile-menu-toggle"
          onClick={() => setProfileOpen((open) => !open)}
          type="button"
        >
          <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary/15">
            {avatarLabel}
          </span>
          {sidebar ? (
            <span className="min-w-0 text-left">
              <span className="block truncate text-xs font-semibold text-foreground">
                {session.user.name || session.user.email || t("account")}
              </span>
              <span className="block text-xs font-normal text-muted-foreground">
                {t("account")}
              </span>
            </span>
          ) : null}
        </button>
        {profileOpen ? (
          <div
            aria-label={t("accountNavigation")}
            className={`absolute z-50 w-72 rounded-2xl border border-border bg-popover p-3 shadow-xl ${
              sidebar ? "bottom-full left-0 mb-3" : "right-0 top-full mt-3"
            }`}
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
      {isWorkspaceLayout ? (
        <aside className="fixed inset-y-0 left-0 z-50 hidden w-60 flex-col border-r border-border/70 bg-card/95 px-3 py-4 shadow-xl shadow-background/10 backdrop-blur-xl lg:flex">
          <Link
            aria-label="FinAdvisor"
            className="mb-8 flex items-center gap-3 rounded-xl px-2 py-2 text-lg font-bold tracking-tight text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            href="/app/finadvisor"
          >
            <span className="flex size-9 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-lg shadow-primary/20">
              <Icon className="size-5" name="sparkles" />
            </span>
            FinAdvisor
          </Link>
          <nav aria-label={t("productNavigation")} className="space-y-1">
            <Link
              aria-current={isFinAdvisorActive ? "page" : undefined}
              className={`flex min-h-11 items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                isFinAdvisorActive
                  ? "bg-primary/15 text-primary hover:bg-primary/20"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground"
              }`}
              href="/app/finadvisor"
            >
              <Icon className="size-[1.125rem]" name="sparkles" />
              {toolLabels("tabs.finadvisor")}
            </Link>
            <Link
              aria-current={isDesktopAgentActive ? "page" : undefined}
              className={`flex min-h-11 items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                isDesktopAgentActive
                  ? "bg-primary/15 text-primary hover:bg-primary/20"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground"
              }`}
              href="/desktop-agent"
            >
              <Icon className="size-[1.125rem]" name="download" />
              {toolLabels("tabs.desktopAgent")}
            </Link>
          </nav>
          <div className="mt-auto border-t border-border/70 pt-3">
            {renderProfileMenu(true)}
          </div>
        </aside>
      ) : null}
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
          isWorkspaceLayout
            ? "bg-background/90 backdrop-blur-xl lg:ml-60 lg:w-[calc(100%-15rem)]"
            : scrolled && !isProductRoute
              ? "bg-background/85 shadow-sm backdrop-blur-xl"
              : "bg-background"
        }`}
      >
        <div
          className={`mx-auto flex h-16 items-center justify-between gap-4 px-page max-[240px]:h-12 max-[240px]:gap-1 max-[240px]:px-2 ${
            isWorkspaceLayout ? "max-w-none" : "max-w-7xl"
          }`}
        >
          <Link
            aria-label="FinAdvisor"
            className={`shrink-0 text-xl font-bold tracking-tight text-foreground max-[240px]:text-sm ${
              isWorkspaceLayout ? "lg:hidden" : ""
            }`}
            href="/"
            onClick={() => setMenuOpen(false)}
          >
            FinAdvisor
          </Link>

          {isWorkspaceLayout ? (
            <div className="hidden min-w-0 items-center gap-3 lg:flex">
              <span className="text-sm font-semibold text-foreground">
                {toolLabels("workspace.productLabel")}
              </span>
              <Icon className="size-4 text-primary" name="sparkles" />
              <span aria-hidden="true" className="text-muted-foreground">
                /
              </span>
              <span className="truncate text-sm text-muted-foreground">
                {toolLabels("workspace.breadcrumb")}
              </span>
            </div>
          ) : null}

          {!isProductRoute ? (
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
          ) : null}

          <div className="flex items-center gap-1.5">
            <div
              className={`items-center gap-1.5 ${
                isWorkspaceLayout ? "flex" : "hidden sm:flex"
              }`}
            >
              <LocaleSwitcher />
              <ThemeToggle testId="theme-toggle" />
            </div>
            {isWorkspaceLayout ? (
              <Link
                className="hidden rounded-lg bg-primary px-3 py-2 text-sm font-semibold text-primary-foreground transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 sm:inline-flex"
                href="/app/billing"
              >
                {toolLabels("workspace.upgrade")}
              </Link>
            ) : null}
            {!isProductRoute ? (
              renderProfileMenu()
            ) : null}
            {!isProductRoute ? (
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
            ) : null}
          </div>
        </div>

        {!isProductRoute ? (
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
        ) : null}
      </header>
      {isWorkspaceLayout ? (
        <nav
          aria-label={t("mobileNavigation")}
          className="flex items-center gap-2 overflow-x-auto border-b border-border/70 bg-card/90 px-3 py-2 lg:hidden"
        >
          <Link
            aria-current={isFinAdvisorActive ? "page" : undefined}
            className={`flex min-h-10 shrink-0 items-center gap-2 rounded-lg px-3 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
              isFinAdvisorActive
                ? "bg-primary/10 text-primary"
                : "text-muted-foreground hover:bg-muted"
            }`}
            href="/app/finadvisor"
          >
            <Icon className="size-4" name="sparkles" />
            {toolLabels("tabs.finadvisor")}
          </Link>
          <Link
            aria-current={isDesktopAgentActive ? "page" : undefined}
            className={`flex min-h-10 shrink-0 items-center gap-2 rounded-lg px-3 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
              isDesktopAgentActive
                ? "bg-primary/10 text-primary"
                : "text-muted-foreground hover:bg-muted"
            }`}
            href="/desktop-agent"
          >
            <Icon className="size-4" name="download" />
            {toolLabels("tabs.desktopAgent")}
          </Link>
          <Link
            className="ml-auto flex min-h-10 shrink-0 items-center gap-2 rounded-lg px-3 text-sm font-medium text-muted-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            href={status === "authenticated" ? "/dashboard/settings" : "/login"}
          >
            <Icon className="size-4" name="users" />
            {status === "authenticated" ? t("profile") : t("login")}
          </Link>
        </nav>
      ) : null}
    </>
  );
}

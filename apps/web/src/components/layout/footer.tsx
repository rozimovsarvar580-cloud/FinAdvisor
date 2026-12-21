"use client";

import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";

import { Link } from "@/i18n/navigation";
import { isProductRoutePath } from "@/lib/product-route";

export function Footer() {
  const pathname = usePathname();
  const nav = useTranslations("nav");
  const common = useTranslations("common");
  const footer = useTranslations("common.footer");
  const isProductRoute = isProductRoutePath(pathname);

  const groups = [
    {
      title: footer("product"),
      links: [
        { label: nav("features"), href: "/#features" },
        { label: nav("pricing"), href: "/pricing" }
      ]
    },
    {
      title: footer("company"),
      links: [
        { label: nav("about"), href: "/about" },
        { label: footer("contact"), href: "/contact" }
      ]
    },
    {
      title: footer("resources"),
      links: [
        { label: footer("help"), href: "/faq" },
        { label: footer("changelog"), href: "/changelog" },
        { label: footer("statusPage"), href: "/status" },
        { label: footer("investorBrief"), href: "/investor" },
        { label: footer("terms"), href: "/terms" },
        { label: footer("privacy"), href: "/privacy" },
        { label: footer("refund"), href: "/refund" },
        { label: footer("aiDisclaimer"), href: "/ai-disclaimer" }
      ]
    },
    {
      title: footer("account"),
      links: [
        { label: nav("login"), href: "/login" },
        { label: nav("signup"), href: "/signup" }
      ]
    }
  ];

  if (isProductRoute) {
    return (
      <footer className="border-t border-border/70 bg-gradient-to-r from-background via-card to-background">
        <div className="mx-auto grid max-w-7xl gap-5 px-page py-6 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center">
          <div className="flex items-start gap-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-sm font-bold text-primary">
              F
            </span>
            <div>
              <p className="text-sm font-semibold">FinAdvisor</p>
              <p className="mt-1 max-w-3xl text-xs leading-5 text-muted-foreground">
                {common("disclaimer")}
              </p>
            </div>
          </div>
          <nav
            aria-label={footer("resources")}
            className="flex flex-wrap gap-x-5 gap-y-2"
          >
            {[
              { href: "/terms", label: footer("terms") },
              { href: "/privacy", label: footer("privacy") },
              { href: "/ai-disclaimer", label: footer("aiDisclaimer") }
            ].map((link) => (
              <Link
                className="rounded-sm text-xs font-medium text-muted-foreground underline-offset-4 hover:text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                href={link.href}
                key={link.href}
              >
                {link.label}
              </Link>
            ))}
          </nav>
        </div>
      </footer>
    );
  }

  return (
    <footer className="border-t border-border bg-card">
      <div className="mx-auto max-w-7xl px-page py-12">
        <div className="grid grid-cols-2 gap-8 md:grid-cols-4">
          {groups.map((group) => (
            <section key={group.title}>
              <h2 className="text-sm font-semibold">{group.title}</h2>
              <ul className="mt-4 space-y-3">
                {group.links.map((link) => (
                  <li key={link.href}>
                    <Link
                      className="text-sm text-muted-foreground transition-colors hover:translate-x-0.5 hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                      href={link.href}
                    >
                      {link.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
        <p className="mt-10 border-t border-border pt-6 text-xs leading-6 text-muted-foreground">
          {common("disclaimer")}
        </p>
        <p className="mt-4 text-xs text-muted-foreground">
          © {new Date().getFullYear()} FinAdvisor
        </p>
      </div>
    </footer>
  );
}

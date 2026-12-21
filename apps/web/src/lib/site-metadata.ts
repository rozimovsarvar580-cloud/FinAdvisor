import type { Metadata } from "next";

import { routing } from "@/i18n/routing";
import en from "@/messages/en.json";
import ru from "@/messages/ru.json";
import uz from "@/messages/uz.json";
import { isSupportedLocale, type Locale } from "@/lib/locales";

const messages = { en, ru, uz } as const;
export const siteConfig = {
  name: "FinAdvisor",
  baseUrl: process.env.NEXT_PUBLIC_SITE_URL ?? "https://finadvisor.uz",
  defaultLocale: routing.defaultLocale,
  locales: routing.locales
};

function getLocale(locale: string): Locale {
  return isSupportedLocale(locale) ? locale : siteConfig.defaultLocale;
}

export function getCanonicalUrl(pathname = "/", locale = routing.defaultLocale) {
  const normalizedPath = pathname === "/" ? "/" : pathname.replace(/\/+/g, "/");
  const localizedPath =
    normalizedPath === "/"
      ? `/${getLocale(locale)}`
      : `/${getLocale(locale)}${normalizedPath}`;
  return new URL(localizedPath, siteConfig.baseUrl).toString();
}

export function buildMetadata({
  locale = routing.defaultLocale,
  pathname = "/"
}: {
  locale?: string;
  pathname?: string;
} = {}): Metadata {
  const localizedLocale = getLocale(locale);
  const copy = messages[localizedLocale];
  const canonicalUrl = getCanonicalUrl(pathname, localizedLocale);
  const title = `${siteConfig.name} | ${copy.landing.hero.title}`;
<<<<<<< HEAD
  const description = copy.landing.hero.description;
=======
  const description = `${siteConfig.name}: ${copy.landing.hero.description}`;
>>>>>>> loop/work
  const languages = Object.fromEntries(
    routing.locales.map((item) => {
      const localizedPath = pathname === "/" ? `/${item}` : `/${item}${pathname}`;
      return [item, new URL(localizedPath, siteConfig.baseUrl).toString()];
    })
  );

  return {
    metadataBase: new URL(siteConfig.baseUrl),
    applicationName: siteConfig.name,
    appleWebApp: {
      capable: true,
      title: siteConfig.name,
      statusBarStyle: "default"
    },
    icons: { apple: "/icons/icon-180.png" },
    title,
    description,
    alternates: {
      canonical: canonicalUrl,
      languages
    },
    openGraph: {
      title,
      description,
      url: canonicalUrl,
      siteName: siteConfig.name,
      locale: localizedLocale,
      type: "website"
    },
    twitter: {
      card: "summary_large_image",
      title,
      description
    }
  };
}

export function buildProductStructuredData(locale = routing.defaultLocale) {
  const localizedLocale = getLocale(locale);
  const copy = messages[localizedLocale];
  return {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: siteConfig.name,
    applicationCategory: "BusinessApplication",
    operatingSystem: "Web",
    inLanguage: localizedLocale,
    url: getCanonicalUrl("/", localizedLocale),
    description: copy.landing.hero.description
  };
}

<<<<<<< HEAD
export function buildSitemapEntries() {
=======
export function buildSectorMetadata(
  locale: string,
  sectorId: string,
  sectorName: string
): Metadata {
  const localizedLocale = getLocale(locale);
  const copy = messages[localizedLocale];
  const pathname = `/business-plan/${sectorId}`;
  const canonicalUrl = getCanonicalUrl(pathname, localizedLocale);
  const title = copy.sectorLanding.metaTitle.replace("{sector}", sectorName);
  const description = copy.sectorLanding.metaDescription.replace("{sector}", sectorName);
  const languages = Object.fromEntries(
    routing.locales.map((item) => [
      item,
      new URL(`/${item}${pathname}`, siteConfig.baseUrl).toString()
    ])
  );

  return {
    metadataBase: new URL(siteConfig.baseUrl),
    title,
    description,
    alternates: { canonical: canonicalUrl, languages },
    openGraph: {
      title,
      description,
      url: canonicalUrl,
      siteName: siteConfig.name,
      locale: localizedLocale,
      type: "website"
    },
    twitter: { card: "summary_large_image", title, description }
  };
}

export function buildSectorStructuredData(
  locale: string,
  sectorId: string,
  sectorName: string
) {
  const localizedLocale = getLocale(locale);
  const pathname = `/business-plan/${sectorId}`;
  const url = getCanonicalUrl(pathname, localizedLocale);
  const description = messages[localizedLocale].sectorLanding.metaDescription.replace(
    "{sector}",
    sectorName
  );
  return {
    "@context": "https://schema.org",
    "@type": "WebPage",
    name: sectorName,
    description,
    inLanguage: localizedLocale,
    url,
    breadcrumb: {
      "@type": "BreadcrumbList",
      itemListElement: [
        {
          "@type": "ListItem",
          position: 1,
          name: siteConfig.name,
          item: getCanonicalUrl("/", localizedLocale)
        },
        {
          "@type": "ListItem",
          position: 2,
          name: sectorName,
          item: url
        }
      ]
    }
  };
}

export function buildSitemapEntries(sectorIds: readonly string[] = []) {
>>>>>>> loop/work
  const routes = [
    "/",
    "/about",
    "/pricing",
    "/desktop-agent",
    "/login",
    "/signup",
    "/faq",
    "/changelog",
    "/status",
    "/investor"
  ];
  const sectorRoutes = sectorIds.map((sectorId) => `/business-plan/${sectorId}`);

  return [...routes, ...sectorRoutes].flatMap((route) =>
    routing.locales.map((locale) => {
      const localizedPath = route === "/" ? `/${locale}` : `/${locale}${route}`;
      return {
        url: new URL(localizedPath, siteConfig.baseUrl).toString(),
        lastModified: new Date(),
        changeFrequency: "weekly" as const,
        priority: route === "/" ? 1 : 0.7
      };
    })
  );
}

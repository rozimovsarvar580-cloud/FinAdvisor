import type { ReactNode } from "react";
import { Inter, Plus_Jakarta_Sans } from "next/font/google";
import type { Viewport } from "next";
import { notFound } from "next/navigation";
import { NextIntlClientProvider } from "next-intl";
import { getMessages, setRequestLocale } from "next-intl/server";

import { Footer } from "@/components/layout/footer";
import { Header } from "@/components/layout/header";
import { AnalyticsConsentBanner } from "@/components/legal/analytics-consent-banner";
import { DemoModeBanner } from "@/components/landing/demo-mode-banner";
import { FirstRunGuide } from "@/components/onboarding/first-run-guide";
import { PwaManager } from "@/components/pwa/pwa-manager";
import { SupportFeedbackButton } from "@/components/support/support-feedback-button";
import { ThemeProvider } from "@/components/theme-provider";
import { isSupportedLocale } from "@/lib/locales";
import { buildMetadata, buildProductStructuredData } from "@/lib/site-metadata";
import "../globals.css";

const plusJakarta = Plus_Jakarta_Sans({
  display: "swap",
  preload: true,
  subsets: ["latin", "latin-ext", "cyrillic-ext"],
  variable: "--font-plus-jakarta"
});

const inter = Inter({
  display: "swap",
  preload: true,
  subsets: ["latin", "latin-ext", "cyrillic"],
  variable: "--font-inter"
});

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "hsl(243 75% 59%)" },
    { media: "(prefers-color-scheme: dark)", color: "hsl(243 100% 76%)" }
  ]
};

export function generateStaticParams() {
  return ["uz", "ru", "en"].map((locale) => ({ locale }));
}

export async function generateMetadata({
  params
}: {
  params: { locale: string };
}) {
  return buildMetadata({ locale: params.locale, pathname: "/" });
}

export default async function LocaleLayout({
  children,
  params
}: {
  children: ReactNode;
  params: { locale: string };
}) {
  if (!isSupportedLocale(params.locale)) {
    notFound();
  }

  setRequestLocale(params.locale);
  const messages = await getMessages();
  const structuredData = buildProductStructuredData(params.locale);

  return (
    <html lang={params.locale} suppressHydrationWarning>
      <body
        className={`${plusJakarta.variable} ${inter.variable} min-h-screen bg-background font-sans text-foreground antialiased`}
      >
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: JSON.stringify(structuredData).replace(/</g, "\\u003c")
          }}
        />
        <NextIntlClientProvider messages={messages}>
          <ThemeProvider>
            <PwaManager />
            <DemoModeBanner />
            <Header />
            <FirstRunGuide />
            <SupportFeedbackButton />
            {children}
            <Footer />
            <AnalyticsConsentBanner />
          </ThemeProvider>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}

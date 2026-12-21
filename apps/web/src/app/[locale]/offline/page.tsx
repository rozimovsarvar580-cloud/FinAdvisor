import { notFound } from "next/navigation";

import { Link } from "@/i18n/navigation";
import en from "@/messages/en.json";
import ru from "@/messages/ru.json";
import uz from "@/messages/uz.json";
import { isSupportedLocale, type Locale } from "@/lib/locales";

const messages = { en, ru, uz } as const;

export function generateStaticParams() {
  return ["uz", "ru", "en"].map((locale) => ({ locale }));
}

export default async function OfflinePage({
  params
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isSupportedLocale(locale)) notFound();

  const copy = messages[locale as Locale].common.pwa;
  return (
    <main className="mx-auto flex min-h-[60vh] max-w-3xl flex-col items-center justify-center px-page py-section text-center">
      <h1 className="text-3xl font-semibold tracking-tight">{copy.offlineTitle}</h1>
      <p className="mt-4 max-w-xl text-base leading-7 text-muted-foreground">
        {copy.offlineDescription}
      </p>
      <Link
        className="mt-8 inline-flex rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background motion-reduce:transition-none"
        href="/"
      >
        {copy.returnHome}
      </Link>
    </main>
  );
}

import { notFound, redirect } from "next/navigation";

const locales = ["uz", "ru", "en"] as const;

export default async function AnalysisPage({
  params
}: {
  params: Promise<{ locale: string; planId: string }>;
}) {
  const { locale } = await params;
  if (!locales.includes(locale as (typeof locales)[number])) notFound();

  redirect(`/${locale}/app/tools/plan-analysis`);
}

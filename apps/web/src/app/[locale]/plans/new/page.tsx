import { notFound, redirect } from "next/navigation";

const locales = ["uz", "ru", "en"] as const;

export default async function NewPlanPage({
  params
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!locales.includes(locale as (typeof locales)[number])) notFound();

  redirect(`/${locale}/app/finadvisor`);
}

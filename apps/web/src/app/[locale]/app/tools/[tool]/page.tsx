import { notFound, redirect } from "next/navigation";

const locales = ["uz", "ru", "en"] as const;
const tools = [
  "what-if",
  "plan-analysis",
  "ai-chat",
  "advisor-hub"
];

export function generateStaticParams() {
  return locales.flatMap((locale) =>
    tools.map((tool) => ({ locale, tool }))
  );
}

export default async function ToolPage({
  params
}: {
  params: Promise<{ locale: string; tool: string }>;
}) {
  const { locale, tool } = await params;
  if (
    !locales.includes(locale as (typeof locales)[number]) ||
    !tools.includes(tool as (typeof tools)[number])
  ) {
    notFound();
  }

  redirect(`/${locale}/app/finadvisor`);
}

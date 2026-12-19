import { notFound } from "next/navigation";

import {
  FinAdvisorToolPage,
  type FinAdvisorTool
} from "@/components/finadvisor/finadvisor-tool-page";

const locales = ["uz", "ru", "en"] as const;
const tools: FinAdvisorTool[] = [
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
    !tools.includes(tool as FinAdvisorTool)
  ) {
    notFound();
  }

  return <FinAdvisorToolPage tool={tool as FinAdvisorTool} />;
}

"use client";

import type { ReactNode } from "react";
import { useTranslations } from "next-intl";

import { AIChatPanel } from "@/components/finadvisor/ai-chat-panel";
import { AdvisorHub } from "@/components/finadvisor/advisor-hub";
import { PlanAnalyzer } from "@/components/finadvisor/plan-analyzer";
import { WhatIfPanel } from "@/components/finadvisor/what-if-panel";
import { Link } from "@/i18n/navigation";

export type FinAdvisorTool =
  | "what-if"
  | "plan-analysis"
  | "ai-chat"
  | "advisor-hub";

const tabByTool = {
  "what-if": "whatIf",
  "plan-analysis": "analyzer",
  "ai-chat": "chat",
  "advisor-hub": "advisorHub"
} as const;

export function FinAdvisorToolPage({ tool }: { tool: FinAdvisorTool }) {
  const t = useTranslations("finadvisor");
  let content: ReactNode;
  switch (tool) {
    case "what-if":
      content = <WhatIfPanel />;
      break;
    case "plan-analysis":
      content = <PlanAnalyzer />;
      break;
    case "ai-chat":
      content = <AIChatPanel />;
      break;
    case "advisor-hub":
      content = <AdvisorHub />;
      break;
  }

  return (
    <main className="mx-auto min-h-[calc(100vh-4rem)] max-w-5xl py-5 sm:py-8">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.18em] text-primary">
            FinAdvisor
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">
            {t(`tabs.${tabByTool[tool]}`)}
          </h1>
        </div>
        <Link
          className="rounded-xl border border-border px-4 py-2 text-sm font-medium transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          href="/app/finadvisor"
        >
          {t("tabs.businessPlan")}
        </Link>
      </header>
      {content}
    </main>
  );
}

"use client";

import dynamic from "next/dynamic";
import { useRef, useState, type KeyboardEvent } from "react";
import { useTranslations } from "next-intl";

import { Card } from "@/components/ui/card";
import { PanelLoadingSkeleton } from "@/components/ui/route-states";
import { type PlanResult } from "@/components/finadvisor/plan-wizard";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

const PlanWizard = dynamic(
  () => import("./sector-plan-wizard").then((module) => module.SectorPlanWizard),
  { loading: () => <PanelLoadingSkeleton /> }
);
const CalculatorsPanel = dynamic(
  () => import("./calculators-panel").then((module) => module.CalculatorsPanel),
  { loading: () => <PanelLoadingSkeleton /> }
);
const WhatIfPanel = dynamic(
  () => import("./what-if-panel").then((module) => module.WhatIfPanel),
  { loading: () => <PanelLoadingSkeleton /> }
);
const PlanAnalyzer = dynamic(
  () => import("./plan-analyzer").then((module) => module.PlanAnalyzer),
  { loading: () => <PanelLoadingSkeleton /> }
);
const AIChatPanel = dynamic(
  () => import("./ai-chat-panel").then((module) => module.AIChatPanel),
  { loading: () => <PanelLoadingSkeleton /> }
);
const ReportsPanel = dynamic(
  () => import("./reports-panel").then((module) => module.ReportsPanel),
  { loading: () => <PanelLoadingSkeleton /> }
);
const InvestorMarketplaceSection = dynamic(
  () =>
    import("@/components/investor-marketplace-section").then(
      (module) => module.InvestorMarketplaceSection
    ),
  { loading: () => <PanelLoadingSkeleton /> }
);
const DesktopAgentPanel = dynamic(
  () =>
    import("@/components/desktop-agent-panel").then(
      (module) => module.DesktopAgentPanel
    ),
  { loading: () => <PanelLoadingSkeleton /> }
);
const AdvisorHub = dynamic(
  () => import("./advisor-hub").then((module) => module.AdvisorHub),
  { loading: () => <PanelLoadingSkeleton /> }
);

const tabKeys = [
  "businessPlan",
  "calculators",
  "whatIf",
  "analyzer",
  "chat",
  "advisorHub",
  "reports",
  "investorMarketplace",
  "desktopAgent"
] as const;

type TabKey = (typeof tabKeys)[number];

export function FinAdvisorWorkspace({
  initialSectorId
}: {
  initialSectorId?: string;
}) {
  const t = useTranslations("finadvisor");
  const billing = useTranslations("billing");
  const common = useTranslations("common");
  const [activeTab, setActiveTab] = useState<TabKey>("businessPlan");
  const [planResult, setPlanResult] = useState<PlanResult>();
  const tabListRef = useRef<HTMLElement>(null);

  const handleTabKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (!(event.target instanceof HTMLButtonElement)) return;

    const tabs = Array.from(
      tabListRef.current?.querySelectorAll<HTMLButtonElement>('[role="tab"]') ??
        []
    );
    const currentIndex = tabs.indexOf(event.target);
    if (currentIndex < 0) return;

    let nextIndex: number;
    if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = tabs.length - 1;
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const offset = event.key === "ArrowDown" ? 1 : -1;
      nextIndex = (currentIndex + offset + tabs.length) % tabs.length;
    } else {
      return;
    }

    event.preventDefault();
    tabs[nextIndex].focus();
    setActiveTab(tabKeys[nextIndex]);
  };

  return (
    <main className="mx-auto min-h-[calc(100vh-4rem)] max-w-7xl px-page py-8">
      <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.18em] text-primary">
            FinAdvisor
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">
            {t("title")}
          </h1>
        </div>
        <Link
          className="rounded-xl border border-border px-4 py-2 text-sm font-medium transition-colors hover:bg-muted"
          href="/app/billing"
        >
          {billing("openPage")}
        </Link>
      </div>
      <p className="mb-6 rounded-xl border border-border bg-muted/50 px-4 py-3 text-sm leading-6 text-muted-foreground">
        {common("disclaimer")}
      </p>
      <div className="grid gap-6 lg:grid-cols-[250px_minmax(0,1fr)]">
        <Card className="h-fit p-3">
          <nav
            aria-label={t("navigationLabel")}
            className="space-y-1"
            role="tablist"
            aria-orientation="vertical"
            onKeyDown={handleTabKeyDown}
            ref={tabListRef}
          >
            {tabKeys.map((tab) => (
              <button
                aria-selected={activeTab === tab}
                aria-controls="finadvisor-workspace-panel"
                className={cn(
                  "flex w-full items-center rounded-lg px-3 py-2.5 text-left text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background motion-reduce:transition-none",
                  activeTab === tab
                    ? "bg-primary/10 text-primary"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                )}
                id={`finadvisor-tab-${tab}`}
                key={tab}
                onClick={() => setActiveTab(tab)}
                role="tab"
                tabIndex={activeTab === tab ? 0 : -1}
                type="button"
              >
                {t(`tabs.${tab}`)}
              </button>
            ))}
          </nav>
        </Card>
        <section
          aria-live="polite"
          aria-labelledby={`finadvisor-tab-${activeTab}`}
          className="min-w-0"
          id="finadvisor-workspace-panel"
          role="tabpanel"
          tabIndex={0}
        >
          {activeTab === "businessPlan" ? (
            <PlanWizard
              initialSectorId={initialSectorId}
              onGenerated={(result) => {
                setPlanResult(result);
                setActiveTab("reports");
              }}
            />
          ) : null}
          {activeTab === "calculators" ? <CalculatorsPanel /> : null}
          {activeTab === "whatIf" ? <WhatIfPanel /> : null}
          {activeTab === "analyzer" ? <PlanAnalyzer /> : null}
          {activeTab === "chat" ? (
            <AIChatPanel calculations={planResult?.calculations} />
          ) : null}
          {activeTab === "advisorHub" ? (
            <AdvisorHub calculations={planResult?.calculations} />
          ) : null}
          {activeTab === "reports" ? (
            <ReportsPanel
              onCreatePlan={() => setActiveTab("businessPlan")}
              onPlanUpdated={setPlanResult}
              planResult={planResult}
            />
          ) : null}
          {activeTab === "investorMarketplace" ? (
            <InvestorMarketplaceSection />
          ) : null}
          {activeTab === "desktopAgent" ? <DesktopAgentPanel /> : null}
        </section>
      </div>
    </main>
  );
}

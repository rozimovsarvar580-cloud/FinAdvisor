"use client";

import dynamic from "next/dynamic";
import { useRef, useState, type KeyboardEvent } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { PanelLoadingSkeleton } from "@/components/ui/route-states";
import { SavedPlans } from "@/components/finadvisor/saved-plans";

const AIPlanBuilder = dynamic(
  () =>
    import("./ai-chat-panel").then((module) => ({
      default: ({
        onPlanSaved
      }: {
        onPlanSaved: () => void;
      }) => (
        <module.AIChatPanel
          mode="plan-builder"
          onPlanSaved={onPlanSaved}
        />
      )
    })),
  { loading: () => <PanelLoadingSkeleton /> }
);

export function FinAdvisorWorkspace() {
  const t = useTranslations("finadvisor");
<<<<<<< HEAD
  const billing = useTranslations("billing");
  const common = useTranslations("common");
  const [activeTab, setActiveTab] = useState<TabKey>("businessPlan");
  const [planResult, setPlanResult] = useState<PlanResult>();
  const tabListRef = useRef<HTMLElement>(null);

  const handleTabKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;

    const tabs = Array.from(
      tabListRef.current?.querySelectorAll<HTMLButtonElement>('[role="tab"]') ??
        []
    );
    if (!(event.target instanceof HTMLButtonElement)) return;
    const currentIndex = tabs.indexOf(event.target);
    if (currentIndex < 0) return;

    event.preventDefault();
    const offset = event.key === "ArrowDown" ? 1 : -1;
    const nextIndex = (currentIndex + offset + tabs.length) % tabs.length;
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
          {activeTab === "reports" ? (
            <ReportsPanel
              onPlanUpdated={setPlanResult}
              planResult={planResult}
            />
          ) : null}
          {activeTab === "investorMarketplace" ? (
            <InvestorMarketplaceSection />
          ) : null}
          {activeTab === "desktopAgent" ? <DesktopAgentPanel /> : null}
=======
  const common = useTranslations("common");
  const [isCreatingPlan, setIsCreatingPlan] = useState(false);
  const [plansVersion, setPlansVersion] = useState(0);

  function handlePlanSaved() {
    setIsCreatingPlan(false);
    setPlansVersion((version) => version + 1);
  }

  return (
    <main className="mx-auto min-h-[calc(100vh-4rem)] w-full max-w-[90rem] px-4 py-6 sm:px-7 sm:py-9">
      {isCreatingPlan ? (
        <section className="mb-8 rounded-2xl border border-border/70 bg-card/60 p-4 sm:p-6">
          <div className="mb-4 flex items-center justify-between gap-3">
            <h1 className="text-xl font-semibold tracking-tight">
              {t("workspace.breadcrumb")}
            </h1>
            <Button
              aria-label={t("workspace.closeBuilder")}
              onClick={() => setIsCreatingPlan(false)}
              size="icon"
              type="button"
              variant="outline"
            >
              <Icon className="size-4" name="close" />
            </Button>
          </div>
          <AIPlanBuilder onPlanSaved={handlePlanSaved} />
>>>>>>> loop/work
        </section>
      ) : null}

      <SavedPlans
        embedded
        key={plansVersion}
        onCreatePlan={() => setIsCreatingPlan(true)}
      />
      <p className="mt-8 border-t border-border/70 pt-5 text-xs leading-5 text-muted-foreground">
        {common("disclaimer")}
      </p>
    </main>
  );
}

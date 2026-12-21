"use client";

import dynamic from "next/dynamic";
import { useState } from "react";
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

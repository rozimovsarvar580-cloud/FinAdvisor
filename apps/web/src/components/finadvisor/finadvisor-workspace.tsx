"use client";

import dynamic from "next/dynamic";
import { useTranslations } from "next-intl";

import { PanelLoadingSkeleton } from "@/components/ui/route-states";
import { type PlanResult } from "@/components/finadvisor/plan-wizard";
import { useRouter } from "@/i18n/navigation";

const PlanWizard = dynamic(
  () => import("./sector-plan-wizard").then((module) => module.SectorPlanWizard),
  { loading: () => <PanelLoadingSkeleton /> }
);

export function FinAdvisorWorkspace({
  initialSectorId
}: {
  initialSectorId?: string;
}) {
  const t = useTranslations("finadvisor");
  const common = useTranslations("common");
  const router = useRouter();

  function onGenerated(result: PlanResult) {
    router.push(`/app/reports?planId=${encodeURIComponent(result.plan_id)}`);
  }

  return (
    <main className="mx-auto min-h-[calc(100vh-4rem)] max-w-5xl py-5 sm:py-8">
      <header className="mb-6">
        <p className="text-sm font-semibold uppercase tracking-[0.18em] text-primary">
          FinAdvisor
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight">
          {t("tabs.businessPlan")}
        </h1>
      </header>
      <p className="mb-6 rounded-xl border border-border bg-muted/50 px-4 py-3 text-sm leading-6 text-muted-foreground">
        {common("disclaimer")}
      </p>
      <PlanWizard
        initialSectorId={initialSectorId}
        onGenerated={onGenerated}
      />
    </main>
  );
}

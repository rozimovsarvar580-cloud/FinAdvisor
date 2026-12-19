"use client";

import { useEffect, useState } from "react";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";
import { z } from "zod";

import { ReportsPanel } from "@/components/finadvisor/reports-panel";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Link, useRouter } from "@/i18n/navigation";
import {
  planResultSchema,
  type PlanResult
} from "@/components/finadvisor/plan-wizard";

const savedPlanDetailsSchema = z.object({
  plan_id: z.string().min(1),
  business_name: z.string(),
  location: z.string(),
  sector_id: z.string(),
  inputs: z.record(z.unknown()),
  created_at: z.string(),
  generated_plan: z.unknown().nullable()
});

export function SavedPlanDetails({ planId }: { planId: string }) {
  const t = useTranslations("routeCopy");
  const { data: session, status } = useSession();
  const router = useRouter();
  const [plan, setPlan] = useState<PlanResult>();
  const [savedPlan, setSavedPlan] =
    useState<z.infer<typeof savedPlanDetailsSchema>>();
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);

  useEffect(() => {
    const accessToken = session?.accessToken;
    if (status === "loading") return;
    if (!accessToken) {
      setPlan(undefined);
      setIsLoading(false);
      return;
    }

    let active = true;
    async function loadPlan() {
      setIsLoading(true);
      setHasError(false);
      try {
        const response = await fetch(
          `/api/plans/${encodeURIComponent(planId)}`,
          {
            headers: { Authorization: `Bearer ${accessToken}` },
            cache: "no-store"
          }
        );
        if (!response.ok) {
          if (active) {
            setPlan(undefined);
            setSavedPlan(undefined);
            setHasError(true);
          }
          return;
        }
        const detail = savedPlanDetailsSchema.parse(await response.json());
        const generatedPlan = detail.generated_plan
          ? planResultSchema.parse(detail.generated_plan)
          : undefined;
        if (active) {
          setSavedPlan(detail);
          setPlan(generatedPlan);
        }
      } catch (error) {
        if (!active) return;
        if (
          error instanceof TypeError ||
          error instanceof SyntaxError ||
          error instanceof z.ZodError
        ) {
          setPlan(undefined);
          setSavedPlan(undefined);
          setHasError(true);
        } else {
          throw error;
        }
      } finally {
        if (active) setIsLoading(false);
      }
    }

    void loadPlan();
    return () => {
      active = false;
    };
  }, [planId, session?.accessToken, status]);

  if (status === "loading" || isLoading) {
    return (
      <p className="py-12 text-center text-sm text-muted-foreground" role="status">
        {t("plans.loading")}
      </p>
    );
  }

  if (!session?.accessToken) {
    return (
      <EmptyState
        action={
          <Button asChild>
            <Link href="/login">{t("common.signIn")}</Link>
          </Button>
        }
        description={t("plans.signInRequired")}
        title={t("plans.title")}
      />
    );
  }

  if (hasError || !savedPlan) {
    return (
      <main className="mx-auto max-w-5xl py-5 sm:py-8">
        <EmptyState
          action={
            <Button asChild variant="outline">
              <Link href="/plans">{t("common.backToPlans")}</Link>
            </Button>
          }
          description={t("plans.detailFailed")}
          title={t("plans.title")}
        />
      </main>
    );
  }

  return (
    <main className="mx-auto min-h-[calc(100vh-4rem)] max-w-5xl py-5 sm:py-8">
      <header className="mb-6">
        <p className="text-sm font-semibold uppercase tracking-[0.18em] text-primary">
          FinAdvisor
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight">
          {savedPlan.business_name}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {savedPlan.location}
        </p>
        <p className="mt-2 text-xs text-muted-foreground">
          {t("plans.detailsTitle", { planId })}
        </p>
      </header>
      {plan ? (
        <ReportsPanel
          onCreatePlan={() => router.push("/app/finadvisor")}
          onPlanUpdated={setPlan}
          planResult={plan}
        />
      ) : (
        <Card className="space-y-4 p-6">
          <div>
            <h2 className="text-xl font-semibold">{t("plans.draftSaved")}</h2>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              {t("plans.noGeneratedReport")}
            </p>
          </div>
          <Button
            onClick={() =>
              router.push(`/app/finadvisor?sector=${encodeURIComponent(savedPlan.sector_id)}`)
            }
          >
            {t("plans.openPlanBuilder")}
          </Button>
        </Card>
      )}
    </main>
  );
}

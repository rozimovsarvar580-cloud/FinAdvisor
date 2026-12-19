"use client";

import { useEffect, useState } from "react";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";
import { z } from "zod";

import { ReportsPanel } from "@/components/finadvisor/reports-panel";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import { Link, useRouter } from "@/i18n/navigation";
import {
  planResultSchema,
  type PlanResult
} from "@/components/finadvisor/plan-wizard";

const savedPlanSchema = z.object({
  id: z.string().min(1),
  business_name: z.string(),
  location: z.string(),
  sector_id: z.string(),
  created_at: z.string()
});
const savedPlansSchema = z.object({ items: z.array(savedPlanSchema) });
const savedPlanDetailsSchema = z.object({
  plan_id: z.string().min(1),
  business_name: z.string(),
  location: z.string(),
  sector_id: z.string(),
  inputs: z.record(z.unknown()),
  created_at: z.string(),
  generated_plan: z.unknown().nullable()
});

export function SavedPlanReports({
  requestedPlanId
}: {
  requestedPlanId?: string;
}) {
  const t = useTranslations("routeCopy");
  const reportMessages = useTranslations("finadvisor.reports");
  const router = useRouter();
  const { data: session, status } = useSession();
  const [plans, setPlans] = useState<z.infer<typeof savedPlanSchema>[]>([]);
  const [selectedPlanId, setSelectedPlanId] = useState("");
  const [selectedPlan, setSelectedPlan] =
    useState<z.infer<typeof savedPlanDetailsSchema>>();
  const [planResult, setPlanResult] = useState<PlanResult>();
  const [isLoadingPlans, setIsLoadingPlans] = useState(true);
  const [isLoadingPlan, setIsLoadingPlan] = useState(false);
  const [loadError, setLoadError] = useState<"loadFailed" | "detailFailed">();

  useEffect(() => {
    const accessToken = session?.accessToken;
    if (status === "loading") return;
    if (!accessToken) {
      setPlans([]);
      setSelectedPlanId("");
      setIsLoadingPlans(false);
      return;
    }

    let active = true;
    async function loadPlans() {
      setIsLoadingPlans(true);
      setLoadError(undefined);
      try {
        const response = await fetch("/api/plans/mine", {
          headers: { Authorization: `Bearer ${accessToken}` },
          cache: "no-store"
        });
        if (!response.ok) {
          if (active) {
            setPlans([]);
            setSelectedPlanId("");
            setLoadError("loadFailed");
          }
          return;
        }
        const parsed = savedPlansSchema.parse(await response.json());
        if (!active) return;
        setPlans(parsed.items);
        setSelectedPlanId((current) => {
          if (requestedPlanId && parsed.items.some((plan) => plan.id === requestedPlanId)) {
            return requestedPlanId;
          }
          if (current && parsed.items.some((plan) => plan.id === current)) {
            return current;
          }
          return parsed.items[0]?.id ?? "";
        });
      } catch (error) {
        if (!active) return;
        if (
          error instanceof TypeError ||
          error instanceof SyntaxError ||
          error instanceof z.ZodError
        ) {
          setPlans([]);
          setSelectedPlanId("");
          setLoadError("loadFailed");
        } else {
          throw error;
        }
      } finally {
        if (active) setIsLoadingPlans(false);
      }
    }

    void loadPlans();
    return () => {
      active = false;
    };
  }, [requestedPlanId, session?.accessToken, status]);

  useEffect(() => {
    const accessToken = session?.accessToken;
    if (!selectedPlanId || !accessToken) {
      setPlanResult(undefined);
      setSelectedPlan(undefined);
      setIsLoadingPlan(false);
      return;
    }

    let active = true;
    async function loadPlan() {
      setIsLoadingPlan(true);
      setLoadError(undefined);
      setPlanResult(undefined);
      setSelectedPlan(undefined);
      try {
        const response = await fetch(
          `/api/plans/${encodeURIComponent(selectedPlanId)}`,
          {
            headers: { Authorization: `Bearer ${accessToken}` },
            cache: "no-store"
          }
        );
        if (!response.ok) {
          if (active) setLoadError("detailFailed");
          return;
        }
        const detail = savedPlanDetailsSchema.parse(await response.json());
        const generatedPlan = detail.generated_plan
          ? planResultSchema.parse(detail.generated_plan)
          : undefined;
        if (active) {
          setSelectedPlan(detail);
          setPlanResult(generatedPlan);
        }
      } catch (error) {
        if (!active) return;
        if (
          error instanceof TypeError ||
          error instanceof SyntaxError ||
          error instanceof z.ZodError
        ) {
          setLoadError("detailFailed");
        } else {
          throw error;
        }
      } finally {
        if (active) setIsLoadingPlan(false);
      }
    }

    void loadPlan();
    return () => {
      active = false;
    };
  }, [selectedPlanId, session?.accessToken]);

  if (status === "loading" || isLoadingPlans) {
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

  return (
    <main className="mx-auto min-h-[calc(100vh-4rem)] max-w-5xl py-5 sm:py-8">
      <header className="mb-6">
        <p className="text-sm font-semibold uppercase tracking-[0.18em] text-primary">
          FinAdvisor
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight">
          {t("reports.title")}
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">
          {t("reports.description")}
        </p>
      </header>
      {loadError ? (
        <p className="mb-5 text-sm text-destructive" role="alert">
          {t(`plans.${loadError}`)}
        </p>
      ) : null}
      {!plans.length ? (
        <EmptyState
          action={
            <Button onClick={() => router.push("/app/finadvisor")}>
              {reportMessages("createPlanAction")}
            </Button>
          }
          description={reportMessages("emptyDescription")}
          title={reportMessages("emptyTitle")}
        />
      ) : (
        <>
          <div className="mb-5 flex flex-wrap items-end justify-between gap-4 rounded-2xl border border-border bg-card p-4">
            <div className="min-w-[min(100%,18rem)] flex-1 space-y-2">
              <label className="text-sm font-medium" htmlFor="saved-report-plan">
                {t("plans.choosePlan")}
              </label>
              <Select
                id="saved-report-plan"
                onChange={(event) => {
                  setSelectedPlanId(event.target.value);
                  setLoadError(undefined);
                }}
                value={selectedPlanId}
              >
                {plans.map((plan) => (
                  <option key={plan.id} value={plan.id}>
                    {plan.business_name} · {plan.location}
                  </option>
                ))}
              </Select>
            </div>
            <Button
              onClick={() => router.push("/app/finadvisor")}
              type="button"
              variant="outline"
            >
              {reportMessages("createPlanAction")}
            </Button>
          </div>
          {isLoadingPlan ? (
            <p className="py-8 text-center text-sm text-muted-foreground" role="status">
              {t("plans.loading")}
            </p>
          ) : planResult ? (
            <ReportsPanel
              onCreatePlan={() => router.push("/app/finadvisor")}
              onPlanUpdated={setPlanResult}
              planResult={planResult}
            />
          ) : loadError ? (
            <EmptyState
              description={t("plans.detailFailed")}
              title={t("plans.title")}
            />
          ) : selectedPlan ? (
            <section className="rounded-2xl border border-border bg-card p-6">
              <h2 className="text-xl font-semibold">{t("plans.draftSaved")}</h2>
              <p className="mt-2 text-sm text-muted-foreground">
                {selectedPlan.business_name} · {selectedPlan.location}
              </p>
              <p className="mt-3 text-sm leading-6 text-muted-foreground">
                {t("plans.noGeneratedReport")}
              </p>
              <Button
                className="mt-5"
                onClick={() =>
                  router.push(`/app/finadvisor?sector=${encodeURIComponent(selectedPlan.sector_id)}`)
                }
              >
                {t("plans.openPlanBuilder")}
              </Button>
            </section>
          ) : null}
        </>
      )}
    </main>
  );
}

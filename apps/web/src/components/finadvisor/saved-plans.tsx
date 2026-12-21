"use client";

import { useEffect, useState } from "react";
import { useSession } from "next-auth/react";
import { useLocale, useTranslations } from "next-intl";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Link } from "@/i18n/navigation";
import { formatDateTime } from "@/lib/format";

const savedPlanSchema = z.object({
  id: z.string().min(1),
  business_name: z.string(),
  location: z.string(),
  sector_id: z.string(),
  created_at: z.string()
});
const savedPlansSchema = z.object({ items: z.array(savedPlanSchema) });

export function SavedPlans({
  embedded = false,
  onCreatePlan
}: {
  embedded?: boolean;
  onCreatePlan?: () => void;
}) {
  const t = useTranslations("routeCopy");
  const locale = useLocale();
  const { data: session, status } = useSession();
  const [plans, setPlans] = useState<z.infer<typeof savedPlanSchema>[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);
  const Container = embedded ? "section" : "main";

  function createPlanAction() {
    if (onCreatePlan) {
      return (
        <Button onClick={onCreatePlan} type="button">
          {t("common.createPlan")}
        </Button>
      );
    }

    return (
      <Button asChild>
        <Link href="/app/finadvisor">{t("common.createPlan")}</Link>
      </Button>
    );
  }

  useEffect(() => {
    const accessToken = session?.accessToken;
    if (status === "loading") return;
    if (!accessToken) {
      setPlans([]);
      setIsLoading(false);
      return;
    }

    let active = true;
    async function loadPlans() {
      setIsLoading(true);
      setHasError(false);
      try {
        const response = await fetch("/api/plans/mine", {
          headers: { Authorization: `Bearer ${accessToken}` },
          cache: "no-store"
        });
        if (!response.ok) {
          if (active) {
            setPlans([]);
            setHasError(true);
          }
          return;
        }
        const result = savedPlansSchema.parse(await response.json());
        if (active) setPlans(result.items);
      } catch (error) {
        if (!active) return;
        if (
          error instanceof TypeError ||
          error instanceof SyntaxError ||
          error instanceof z.ZodError
        ) {
          setPlans([]);
          setHasError(true);
        } else {
          throw error;
        }
      } finally {
        if (active) setIsLoading(false);
      }
    }

    void loadPlans();
    return () => {
      active = false;
    };
  }, [session?.accessToken, status]);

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

  return (
    <Container
      className={`w-full ${
        embedded
          ? "min-h-0"
          : "mx-auto min-h-[calc(100vh-4rem)] max-w-5xl py-5 sm:py-8"
      }`}
    >
      <header className="mb-7 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.18em] text-primary">
            FinAdvisor
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">
            {t("plans.title")}
          </h1>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            {t("plans.description")}
          </p>
        </div>
        {createPlanAction()}
      </header>
      {hasError ? (
        <p className="mb-5 text-sm text-destructive" role="alert">
          {t("plans.loadFailed")}
        </p>
      ) : plans.length ? (
        <ul className="grid gap-4 md:grid-cols-2">
          {plans.map((plan) => (
            <li key={plan.id}>
              <Card className="h-full p-5 transition-colors hover:border-primary/50">
                <Link
                  className="block h-full rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  href={`/plans/${encodeURIComponent(plan.id)}`}
                >
                  <h2 className="text-lg font-semibold">{plan.business_name}</h2>
                  <p className="mt-1 text-sm text-muted-foreground">
                    {plan.location}
                  </p>
                  <p className="mt-4 text-xs text-muted-foreground">
                    {t("plans.createdAt", {
                      date: formatDateTime(plan.created_at, locale)
                    })}
                  </p>
                </Link>
              </Card>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          action={createPlanAction()}
          description={t("plans.emptyDescription")}
          title={t("plans.emptyTitle")}
        />
      )}
    </Container>
  );
}

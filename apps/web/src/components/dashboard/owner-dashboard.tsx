"use client";

import { useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useSession } from "next-auth/react";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Icon } from "@/components/ui/icon";
import { Link } from "@/i18n/navigation";
import { formatDate, formatNumber, formatPercent } from "@/lib/format";

const decimalStringSchema = z.string().regex(/^-?\d+(?:\.\d+)?$/);

const healthSchema = z.object({
  overall_score: decimalStringSchema,
  liquidity_runway_months: decimalStringSchema,
  gross_margin_percent: decimalStringSchema,
  benchmark_verified: z.boolean()
});

const reportInputSchema = z
  .object({ health_check: healthSchema.optional() })
  .passthrough();

const recommendationSchema = z.object({
  title: z.string().min(1),
  why: z.string().min(1),
  priority: z.enum(["urgent", "high", "medium", "low"]),
  expected_impact: z.string(),
  effort: z.string(),
  concrete_steps: z.array(z.string()).default([]),
  metric_to_track: z.string().default("")
});

const reportOutputSchema = z
  .object({
    recommendations: z.array(recommendationSchema).default([])
  })
  .passthrough();

const reportSchema = z.object({
  id: z.string(),
  input: z.unknown(),
  output: z.unknown(),
  created_at: z.string().datetime({ offset: true })
});

const reportListSchema = z.object({ items: z.array(reportSchema) });

type Recommendation = z.infer<typeof recommendationSchema>;
type HealthCheck = z.infer<typeof healthSchema>;
type DashboardReport = {
  id: string;
  created_at: string;
  health: HealthCheck;
  recommendations: Recommendation[];
};
type DashboardState =
  | { status: "loading" }
  | { status: "error"; errorKey: string }
  | { status: "ready"; reports: DashboardReport[] };

function dashboardReports(value: unknown): DashboardReport[] {
  const parsed = reportListSchema.parse(value);
  return parsed.items.flatMap((report) => {
    const input = reportInputSchema.parse(report.input);
    if (!input.health_check) return [];

    const output = reportOutputSchema.parse(report.output);
    return [
      {
        id: report.id,
        created_at: report.created_at,
        health: input.health_check,
        recommendations: output.recommendations
      }
    ];
  });
}

export function OwnerDashboard() {
  const t = useTranslations("ownerDashboard");
  const locale = useLocale();
  const { data: session, status: sessionStatus } = useSession();
  const [state, setState] = useState<DashboardState>({ status: "loading" });
  const [retryCount, setRetryCount] = useState(0);
  const accessToken = session?.accessToken;

  useEffect(() => {
    let active = true;
    if (sessionStatus === "loading") {
      setState({ status: "loading" });
      return () => {
        active = false;
      };
    }
    if (sessionStatus !== "authenticated" || !accessToken) {
      setState({ status: "error", errorKey: "sessionRequired" });
      return () => {
        active = false;
      };
    }

    setState({ status: "loading" });
    void fetch("/api/advisor/reports?type=financial_management&limit=50", {
      headers: { Authorization: `Bearer ${accessToken}` },
      cache: "no-store"
    })
      .then(async (response) => {
        if (!response.ok) {
          if (active) {
            setState({
              status: "error",
              errorKey:
                response.status === 401
                  ? "sessionRequired"
                  : response.status === 403
                    ? "notAuthorized"
                    : "loadFailed"
            });
          }
          return;
        }

        const reports = dashboardReports(await response.json()).slice(0, 5);
        if (active) setState({ status: "ready", reports });
      })
      .catch((cause: unknown) => {
        if (!active) return;
        if (cause instanceof z.ZodError || cause instanceof SyntaxError) {
          setState({ status: "error", errorKey: "invalidResponse" });
        } else if (cause instanceof TypeError) {
          setState({ status: "error", errorKey: "unavailable" });
        } else {
          throw cause;
        }
      });

    return () => {
      active = false;
    };
  }, [accessToken, retryCount, sessionStatus]);

  const pageHeader = (
    <header className="relative isolate overflow-hidden rounded-2xl border border-primary/20 bg-gradient-to-br from-card via-card to-primary/5 p-5 shadow-sm max-[240px]:p-3 sm:p-7">
      <div
        aria-hidden="true"
        className="absolute -right-10 -top-14 size-40 rounded-full bg-primary/10 blur-3xl"
      />
      <div className="relative flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary max-[240px]:hidden">
          <Icon className="size-5" name="chart" />
        </span>
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight max-[240px]:text-lg sm:text-3xl">
            {t("title")}
          </h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-muted-foreground max-[240px]:mt-1 max-[240px]:text-xs max-[240px]:leading-4">
            {t("description")}
          </p>
        </div>
      </div>
    </header>
  );

  if (state.status === "loading") {
    return (
      <main className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 max-[240px]:space-y-3 max-[240px]:px-2 max-[240px]:py-2 sm:px-6 sm:py-8">
        {pageHeader}
        <Card className="flex min-h-32 items-center gap-4 p-6">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <Icon className="size-5" name="chart" />
          </span>
          <p role="status">{t("loading")}</p>
        </Card>
      </main>
    );
  }

  if (state.status === "error") {
    return (
      <main className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 max-[240px]:space-y-3 max-[240px]:px-2 max-[240px]:py-2 sm:px-6 sm:py-8">
        {pageHeader}
        <Card className="space-y-4 border-destructive/30 p-6">
          <p className="text-sm text-destructive" role="alert">
            {t(`errors.${state.errorKey}`)}
          </p>
          <Button onClick={() => setRetryCount((count) => count + 1)}>
            {t("retry")}
          </Button>
        </Card>
      </main>
    );
  }

  const latest = state.reports[0];
  if (!latest) {
    return (
      <main className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 max-[240px]:space-y-3 max-[240px]:px-2 max-[240px]:py-2 sm:px-6 sm:py-8">
        {pageHeader}
        <section
          aria-labelledby="dashboard-empty-title"
          className="relative isolate overflow-hidden rounded-2xl border border-border bg-card shadow-sm"
        >
          <div
            aria-hidden="true"
            className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-primary/70 via-primary/30 to-transparent"
          />
          <div className="flex flex-col gap-5 p-5 pt-7 sm:flex-row sm:items-center sm:gap-6 sm:p-7 sm:pt-8">
            <span className="flex size-14 shrink-0 items-center justify-center rounded-2xl bg-primary/10 text-primary">
              <Icon className="size-7" name="fileCheck" />
            </span>
            <div className="min-w-0 flex-1">
              <h2
                className="text-lg font-semibold tracking-tight"
                id="dashboard-empty-title"
              >
                {t("emptyTitle")}
              </h2>
              <p className="mt-2 max-w-3xl text-sm leading-6 text-muted-foreground">
                {t("emptyDescription")}
              </p>
            </div>
            <Button asChild className="shrink-0">
              <Link href="/app/finadvisor">{t("openWorkspace")}</Link>
            </Button>
          </div>
        </section>
      </main>
    );
  }

  const marginHistory = [...state.reports].reverse();
  const [nextAction, ...alerts] = latest.recommendations;

  return (
    <main className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 max-[240px]:space-y-3 max-[240px]:px-2 max-[240px]:py-2 sm:px-6 sm:py-8">
      {pageHeader}

      <section aria-label={t("healthSummary")} className="grid gap-4 sm:grid-cols-2">
        <Card
          aria-labelledby="health-score-title"
          className="relative overflow-hidden p-5 sm:p-6"
          role="group"
        >
          <div className="flex items-center justify-between gap-3">
            <h2
              className="text-sm font-medium text-muted-foreground"
              id="health-score-title"
            >
              {t("healthScore")}
            </h2>
            <span className="flex size-9 items-center justify-center rounded-xl bg-primary/10 text-primary">
              <Icon className="size-4" name="chart" />
            </span>
          </div>
          <p className="mt-3 text-3xl font-semibold tracking-tight">
            {formatNumber(latest.health.overall_score, locale)}
          </p>
          {!latest.health.benchmark_verified ? (
            <p className="mt-2 text-sm text-muted-foreground">
              {t("benchmarkEstimate")}
            </p>
          ) : null}
        </Card>
        <Card
          aria-labelledby="cash-runway-title"
          className="relative overflow-hidden p-5 sm:p-6"
          role="group"
        >
          <div className="flex items-center justify-between gap-3">
            <h2
              className="text-sm font-medium text-muted-foreground"
              id="cash-runway-title"
            >
              {t("cashRunway")}
            </h2>
            <span className="flex size-9 items-center justify-center rounded-xl bg-success/10 text-success">
              <Icon className="size-4" name="wallet" />
            </span>
          </div>
          <p className="mt-3 text-3xl font-semibold tracking-tight">
            {formatNumber(latest.health.liquidity_runway_months, locale)}
            <span className="ml-2 text-base font-normal text-muted-foreground">
              {t("months")}
            </span>
          </p>
        </Card>
      </section>

      <Card className="p-5 sm:p-6">
        <h2 className="text-lg font-semibold">{t("marginTrend")}</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {t("marginTrendDescription")}
        </p>
        <ol
          aria-label={t("marginTrend")}
          className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5"
        >
          {marginHistory.map((report) => (
            <li
              className="rounded-lg border border-border bg-background p-3"
              key={report.id}
            >
              <time
                className="block text-xs text-muted-foreground"
                dateTime={report.created_at}
              >
                {formatDate(report.created_at, locale)}
              </time>
              <p className="mt-1 font-semibold">
                {formatPercent(report.health.gross_margin_percent, locale)}
              </p>
            </li>
          ))}
        </ol>
      </Card>

      <section className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5 sm:p-6">
          <h2 className="text-lg font-semibold">{t("nextBestAction")}</h2>
          {nextAction ? (
            <>
              <h3 className="mt-4 font-semibold">{nextAction.title}</h3>
              <p className="mt-2 text-sm text-muted-foreground">{nextAction.why}</p>
              {nextAction.metric_to_track ? (
                <p className="mt-3 text-sm">
                  <span className="font-medium">{t("metricToTrack")}: </span>
                  {nextAction.metric_to_track}
                </p>
              ) : null}
              <Link
                className="mt-4 inline-flex rounded-sm text-sm font-medium text-primary underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                href="/app/reports"
              >
                {t("openReports")}
              </Link>
            </>
          ) : (
            <p className="mt-3 text-sm text-muted-foreground">
              {t("noNextAction")}
            </p>
          )}
        </Card>

        <Card className="p-5 sm:p-6">
          <h2 className="text-lg font-semibold">{t("alerts")}</h2>
          {alerts.length ? (
            <ul className="mt-4 space-y-3">
              {alerts.map((alert, index) => (
                <li
                  className="rounded-lg border border-border bg-background p-3"
                  key={`${alert.title}-${index}`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-medium">{alert.title}</h3>
                    <span className="rounded-full border border-border px-2 py-1 text-xs">
                      {t(`priorities.${alert.priority}`)}
                    </span>
                  </div>
                  <p className="mt-2 text-sm text-muted-foreground">{alert.why}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-sm text-muted-foreground">{t("noAlerts")}</p>
          )}
        </Card>
      </section>

      <p className="text-sm text-muted-foreground">{t("disclaimer")}</p>
      <p className="text-xs text-muted-foreground">
        {t("lastSaved", { date: formatDate(latest.created_at, locale) })}
      </p>
    </main>
  );
}

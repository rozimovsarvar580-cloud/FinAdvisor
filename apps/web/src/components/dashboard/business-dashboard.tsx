"use client";

import { useEffect, useMemo, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useSession } from "next-auth/react";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Icon } from "@/components/ui/icon";
import { Link } from "@/i18n/navigation";
import { formatMoney, formatNumber, formatPercent } from "@/lib/format";

const decimal = z.string().regex(/^-?\d+(?:\.\d+)?$/);
const nullableDecimal = decimal.nullable();
const monthSchema = z.object({
  month: z.string(),
  revenue: nullableDecimal,
  expenses: nullableDecimal,
  profit: nullableDecimal
});
const forecastPointSchema = z.object({
  month: z.string(),
  x: z.number().int().min(0).max(100),
  y: z.number().int().min(0).max(100),
  revenue: decimal
});
const businessDashboardSchema = z.object({
  business_id: z.string().min(1),
  business_name: z.string(),
  sector_id: z.string(),
  currency: z.enum(["UZS", "USD"]),
  actuals: z.object({
    start_month: z.string(),
    end_date: z.string(),
    revenue: nullableDecimal,
    expenses: nullableDecimal,
    profit: nullableDecimal,
    months: z.array(monthSchema)
  }),
  forecast: z.object({
    months: z.array(monthSchema).length(12).nullable(),
    source: z.enum(["saved_plan", "latest_recorded_month"]).nullable(),
    revenue_growth_percent: nullableDecimal
  }),
  charts: z.object({
    forecast: z.array(forecastPointSchema).length(12).nullable(),
    actuals: z.array(
      z.object({
        month: z.string(),
        revenue_height: z.number().int().min(0).max(100),
        expenses_height: z.number().int().min(0).max(100)
      })
    ),
    startup_budget: z.object({
      capex_share_percent: z.number().int().min(0).max(100).nullable(),
      other_share_percent: z.number().int().min(0).max(100).nullable()
    })
  }),
  startup_budget: z.object({
    total: nullableDecimal,
    equipment_and_capex: nullableDecimal,
    other: nullableDecimal
  }),
  break_even_revenue: nullableDecimal,
  loans: z.object({
    principal: nullableDecimal,
    monthly_payment: nullableDecimal,
    annual_debt_service: nullableDecimal
  }),
  health: z.object({
    score: nullableDecimal,
    status: z.enum(["insufficient_data", "strong", "watch", "weak"]),
    market_size: z.object({
      value: nullableDecimal,
      source: z.string().nullable(),
      verified: z.boolean()
    }),
    risk: z.string(),
    profitability: nullableDecimal,
    benchmark_verified: z.boolean().nullable(),
    benchmark_source: z.string().nullable(),
    ring_dash_offset_percent: z.number().int().min(0).max(100).nullable(),
    missing_fields: z.array(z.string())
  }),
  missing_fields: z.array(z.string()),
  formulas: z.record(z.string())
});
const comparisonSchema = z.object({
  business_id: z.string(),
  business_name: z.string(),
  actual_revenue: nullableDecimal,
  width_percent: z.number().int().min(0).max(100)
});
const overviewSchema = z.object({
  items: z.array(businessDashboardSchema),
  comparison: z.array(comparisonSchema),
  count: z.number().int().nonnegative()
});

type BusinessDashboardData = z.infer<typeof businessDashboardSchema>;
type Overview = z.infer<typeof overviewSchema>;
type DashboardState =
  | { status: "loading" }
  | { status: "error"; errorKey: string }
  | { status: "ready"; overview: Overview };

function formatAmount(value: string | null, currency: string, locale: string) {
  return value === null
    ? null
    : formatMoney(value, currency, locale);
}

function previousLabel(locale: string, month: string) {
  return new Intl.DateTimeFormat(locale, { month: "short" }).format(
    new Date(`${month}-01T00:00:00`)
  );
}

export function BusinessDashboard() {
  const t = useTranslations("businessDashboard");
  const locale = useLocale();
  const { data: session, status: sessionStatus } = useSession();
  const [state, setState] = useState<DashboardState>({ status: "loading" });
  const [selectedBusinessId, setSelectedBusinessId] = useState<string | null>(
    null
  );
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
    void fetch("/api/businesses/dashboard", {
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

        const parsed = overviewSchema.safeParse(await response.json());
        if (!parsed.success) {
          if (active) setState({ status: "error", errorKey: "invalidResponse" });
          return;
        }
        if (active) {
          setState({ status: "ready", overview: parsed.data });
          setSelectedBusinessId((current) =>
            parsed.data.items.some((business) => business.business_id === current)
              ? current
              : parsed.data.items[0]?.business_id ?? null
          );
        }
      })
      .catch((cause: unknown) => {
        if (!active) return;
        if (cause instanceof TypeError) {
          setState({ status: "error", errorKey: "unavailable" });
        } else {
          throw cause;
        }
      });

    return () => {
      active = false;
    };
  }, [accessToken, retryCount, sessionStatus]);

  const selectedBusiness = useMemo(
    () =>
      state.status === "ready"
        ? state.overview.items.find(
            (business) => business.business_id === selectedBusinessId
          ) ?? null
        : null,
    [selectedBusinessId, state]
  );

  function askAIHref(business: BusinessDashboardData, missing: string[]) {
    const translatedMissing = missing
      .map((field) => {
        try {
          return t(`missingFields.${field}`);
        } catch {
          return field;
        }
      })
      .join(", ");
    const prompt = t("aiPrompt", {
      businessName: business.business_name,
      missingFields: translatedMissing
    });
    return `/app/finadvisor?prompt=${encodeURIComponent(prompt)}`;
  }

  if (state.status === "loading") {
    return (
      <main className="mx-auto w-full max-w-7xl space-y-6 px-4 py-6 sm:px-6 sm:py-8">
        <PageHeader title={t("title")} description={t("description")} />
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
      <main className="mx-auto w-full max-w-7xl space-y-6 px-4 py-6 sm:px-6 sm:py-8">
        <PageHeader title={t("title")} description={t("description")} />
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

  if (state.overview.items.length === 0) {
    return (
      <main className="mx-auto w-full max-w-7xl space-y-6 px-4 py-6 sm:px-6 sm:py-8">
        <PageHeader title={t("title")} description={t("description")} />
        <EmptyState
          title={t("emptyTitle")}
          description={t("emptyDescription")}
          href="/app/finadvisor"
          action={t("openFinAdvisor")}
        />
      </main>
    );
  }

  return (
    <main className="mx-auto w-full max-w-7xl space-y-6 px-4 py-6 sm:px-6 sm:py-8">
      <PageHeader title={t("title")} description={t("description")} />
      <section aria-labelledby="business-overview-title" className="space-y-4">
        <div>
          <h2 className="text-xl font-semibold" id="business-overview-title">
            {t("overviewTitle")}
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {t("overviewDescription")}
          </p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {state.overview.items.map((business) => (
            <button
              aria-pressed={business.business_id === selectedBusinessId}
              className="rounded-2xl text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              key={business.business_id}
              onClick={() => setSelectedBusinessId(business.business_id)}
              type="button"
            >
              <Card
                className={`h-full p-4 transition-colors hover:border-primary/40 ${
                  business.business_id === selectedBusinessId
                    ? "border-primary bg-primary/5"
                    : ""
                }`}
              >
                <h3 className="font-semibold">{business.business_name}</h3>
                <p className="mt-2 text-sm text-muted-foreground">
                  {t("actualRevenue")}:{" "}
                  {formatAmount(
                    business.actuals.revenue,
                    business.currency,
                    locale
                  ) ?? t("notAvailable")}
                </p>
                <p className="mt-1 text-sm text-muted-foreground">
                  {t("actualProfit")}:{" "}
                  {formatAmount(
                    business.actuals.profit,
                    business.currency,
                    locale
                  ) ?? t("notAvailable")}
                </p>
              </Card>
            </button>
          ))}
        </div>
        <ComparisonChart overview={state.overview} locale={locale} t={t} />
      </section>

      {selectedBusiness ? (
        <BusinessDetail
          business={selectedBusiness}
          locale={locale}
          t={t}
          askAIHref={askAIHref}
        />
      ) : null}
      <p className="border-t border-border/70 pt-4 text-xs leading-5 text-muted-foreground">
        {t("disclaimer")}
      </p>
    </main>
  );
}

function PageHeader({ title, description }: { title: string; description: string }) {
  return (
    <header className="relative isolate overflow-hidden rounded-2xl border border-primary/20 bg-gradient-to-br from-card via-card to-primary/5 p-5 shadow-sm sm:p-7">
      <div
        aria-hidden="true"
        className="absolute -right-10 -top-14 size-40 rounded-full bg-primary/10 blur-3xl"
      />
      <div className="relative flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
          <Icon className="size-5" name="chart" />
        </span>
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
            {title}
          </h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-muted-foreground">
            {description}
          </p>
        </div>
      </div>
    </header>
  );
}

function EmptyState({
  title,
  description,
  href,
  action
}: {
  title: string;
  description: string;
  href: string;
  action: string;
}) {
  return (
    <Card className="flex flex-col gap-5 p-5 sm:flex-row sm:items-center sm:p-7">
      <span className="flex size-12 shrink-0 items-center justify-center rounded-2xl bg-primary/10 text-primary">
        <Icon className="size-6" name="fileCheck" />
      </span>
      <div className="min-w-0 flex-1">
        <h2 className="font-semibold">{title}</h2>
        <p className="mt-2 text-sm leading-6 text-muted-foreground">
          {description}
        </p>
      </div>
      <Button asChild className="shrink-0">
        <Link href={href}>{action}</Link>
      </Button>
    </Card>
  );
}

function ComparisonChart({
  overview,
  locale,
  t
}: {
  overview: Overview;
  locale: string;
  t: ReturnType<typeof useTranslations<"businessDashboard">>;
}) {
  return (
    <Card className="p-5 sm:p-6">
      <h3 className="font-semibold">{t("comparisonTitle")}</h3>
      <p className="mt-1 text-sm text-muted-foreground">
        {t("comparisonDescription")}
      </p>
      {overview.comparison.length ? (
        <div
          aria-label={t("comparisonTitle")}
          className="mt-5 space-y-3"
          role="img"
        >
          {overview.comparison.map((item) => (
            <div className="grid grid-cols-[minmax(5rem,1fr)_2fr_auto] items-center gap-3" key={item.business_id}>
              <span className="truncate text-sm" title={item.business_name}>
                {item.business_name}
              </span>
              <div className="h-3 overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full bg-primary"
                  style={{ width: `${item.width_percent}%` }}
                  title={
                    item.actual_revenue === null
                      ? t("notAvailable")
                      : formatMoney(item.actual_revenue, "UZS", locale)
                  }
                />
              </div>
              <span className="text-right text-xs tabular-nums text-muted-foreground">
                {item.actual_revenue === null
                  ? t("notAvailable")
                  : formatMoney(item.actual_revenue, "UZS", locale)}
              </span>
            </div>
          ))}
        </div>
      ) : (
        <p className="mt-4 text-sm text-muted-foreground">{t("notAvailable")}</p>
      )}
      <ul className="sr-only">
        {overview.comparison.map((item) => (
          <li key={item.business_id}>
            {item.business_name}:{" "}
            {item.actual_revenue === null
              ? t("notAvailable")
              : formatMoney(item.actual_revenue, "UZS", locale)}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function BusinessDetail({
  business,
  locale,
  t,
  askAIHref
}: {
  business: BusinessDashboardData;
  locale: string;
  t: ReturnType<typeof useTranslations<"businessDashboard">>;
  askAIHref: (business: BusinessDashboardData, missing: string[]) => string;
}) {
  return (
    <section
      aria-labelledby="business-detail-title"
      className="space-y-4"
      key={business.business_id}
    >
      <div>
        <p className="text-sm text-muted-foreground">{t("detailEyebrow")}</p>
        <h2 className="text-xl font-semibold" id="business-detail-title">
          {business.business_name}
        </h2>
      </div>
      <KeyFigures business={business} locale={locale} t={t} />
      <div className="grid gap-4 xl:grid-cols-2">
        <ForecastChart business={business} locale={locale} t={t} />
        <StartupBudgetChart business={business} locale={locale} t={t} />
        <HealthChart business={business} locale={locale} t={t} />
        <ActualsChart business={business} locale={locale} t={t} />
      </div>
      {business.missing_fields.length ? (
        <EmptyState
          title={t("missingTitle")}
          description={t("missingDescription", {
            fields: business.missing_fields
              .map((field) => {
                try {
                  return t(`missingFields.${field}`);
                } catch {
                  return field;
                }
              })
              .join(", ")
          })}
          href={askAIHref(business, business.missing_fields)}
          action={t("askAI")}
        />
      ) : null}
    </section>
  );
}

function KeyFigures({
  business,
  locale,
  t
}: {
  business: BusinessDashboardData;
  locale: string;
  t: ReturnType<typeof useTranslations<"businessDashboard">>;
}) {
  const figures = [
    ["actualRevenue", business.actuals.revenue],
    ["actualExpenses", business.actuals.expenses],
    ["actualProfit", business.actuals.profit],
    ["revenueGrowth", business.forecast.revenue_growth_percent],
    ["breakEven", business.break_even_revenue],
    ["startupBudget", business.startup_budget.total],
    ["loanPrincipal", business.loans.principal],
    ["monthlyLoanPayment", business.loans.monthly_payment]
  ] as const;
  return (
    <section aria-label={t("keyFigures")} className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {figures.map(([key, value]) => (
        <Card className="p-4" key={key}>
          <h3 className="text-sm text-muted-foreground">{t(key)}</h3>
          <p className="mt-2 break-words text-lg font-semibold tabular-nums">
            {value === null
              ? t("notAvailable")
              : key === "revenueGrowth"
                ? formatPercent(value, locale)
                : formatMoney(value, business.currency, locale)}
          </p>
        </Card>
      ))}
    </section>
  );
}

function ForecastChart({
  business,
  locale,
  t
}: {
  business: BusinessDashboardData;
  locale: string;
  t: ReturnType<typeof useTranslations<"businessDashboard">>;
}) {
  const points = business.charts.forecast;
  return (
    <Card className="p-5 sm:p-6">
      <h3 className="font-semibold">{t("forecastTitle")}</h3>
      <p className="mt-1 text-sm text-muted-foreground">
        {business.forecast.source
          ? t(`forecastSources.${business.forecast.source}`)
          : t("notAvailable")}
      </p>
      {points ? (
        <>
          <svg
            aria-labelledby="forecast-chart-title forecast-chart-description"
            className="mt-4 h-48 w-full overflow-visible"
            role="img"
            viewBox="0 0 100 100"
          >
            <title id="forecast-chart-title">{t("forecastTitle")}</title>
            <desc id="forecast-chart-description">{t("forecastDescription")}</desc>
            <polyline
              className="text-primary"
              fill="none"
              points={points.map((point) => `${point.x},${point.y}`).join(" ")}
              stroke="currentColor"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="2"
            />
            {points.map((point) => (
              <circle
                cx={point.x}
                cy={point.y}
                className="fill-primary stroke-background"
                key={point.month}
                r="2"
                strokeWidth="1"
                tabIndex={0}
              >
                <title>
                  {t("chartTooltip", {
                    month: point.month,
                    value: formatMoney(point.revenue, business.currency, locale)
                  })}
                </title>
              </circle>
            ))}
          </svg>
          <ol className="mt-2 flex flex-wrap justify-between gap-2 text-xs text-muted-foreground">
            {points.filter((_, index) => index % 3 === 0).map((point) => (
              <li key={point.month}>{previousLabel(locale, point.month)}</li>
            ))}
          </ol>
          <table className="sr-only">
            <caption>{t("forecastDescription")}</caption>
            <thead>
              <tr><th>{t("monthLabel")}</th><th>{t("actualRevenue")}</th></tr>
            </thead>
            <tbody>
              {business.forecast.months?.map((month) => (
                <tr key={month.month}>
                  <th>{month.month}</th>
                  <td>{formatAmount(month.revenue, business.currency, locale) ?? t("notAvailable")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : (
        <ChartEmpty business={business} t={t} field="revenue_forecast" />
      )}
    </Card>
  );
}

function StartupBudgetChart({
  business,
  locale,
  t
}: {
  business: BusinessDashboardData;
  locale: string;
  t: ReturnType<typeof useTranslations<"businessDashboard">>;
}) {
  const { capex_share_percent, other_share_percent } =
    business.charts.startup_budget;
  const hasSplit =
    capex_share_percent !== null && other_share_percent !== null;
  return (
    <Card className="p-5 sm:p-6">
      <h3 className="font-semibold">{t("budgetTitle")}</h3>
      {hasSplit ? (
        <>
          <div
            aria-label={t("budgetDescription")}
            className="mt-5 flex h-7 overflow-hidden rounded-full bg-muted"
            role="img"
          >
            <div
              className="h-full bg-primary"
              style={{ width: `${capex_share_percent}%` }}
              title={t("budgetTooltip", {
                label: t("equipmentAndCapex"),
                value: formatAmount(
                  business.startup_budget.equipment_and_capex,
                  business.currency,
                  locale
                ) ?? t("notAvailable")
              })}
            />
            <div
              className="h-full bg-secondary"
              style={{ width: `${other_share_percent}%` }}
              title={t("budgetTooltip", {
                label: t("otherBudget"),
                value: formatAmount(
                  business.startup_budget.other,
                  business.currency,
                  locale
                ) ?? t("notAvailable")
              })}
            />
          </div>
          <ul className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
            <li className="flex justify-between gap-3">
              <span>{t("equipmentAndCapex")}</span>
              <span className="font-medium tabular-nums">
                {formatAmount(
                  business.startup_budget.equipment_and_capex,
                  business.currency,
                  locale
                ) ?? t("notAvailable")}
              </span>
            </li>
            <li className="flex justify-between gap-3">
              <span>{t("otherBudget")}</span>
              <span className="font-medium tabular-nums">
                {formatAmount(
                  business.startup_budget.other,
                  business.currency,
                  locale
                ) ?? t("notAvailable")}
              </span>
            </li>
          </ul>
        </>
      ) : (
        <ChartEmpty business={business} t={t} field="startup_budget_split" />
      )}
    </Card>
  );
}

function HealthChart({
  business,
  locale,
  t
}: {
  business: BusinessDashboardData;
  locale: string;
  t: ReturnType<typeof useTranslations<"businessDashboard">>;
}) {
  const healthScore = business.health.score;
  const healthStatusLabel =
    business.health.status === "strong"
      ? t("healthStatus.strong")
      : business.health.status === "watch"
        ? t("healthStatus.watch")
        : business.health.status === "weak"
          ? t("healthStatus.weak")
          : t("riskNotAssessed");
  return (
    <Card className="p-5 sm:p-6">
      <h3 className="font-semibold">{t("healthTitle")}</h3>
      <div className="mt-4 flex flex-wrap items-center gap-5">
        <svg
          aria-label={t("healthDescription")}
          className="size-28 shrink-0 text-muted-foreground"
          role="img"
          viewBox="0 0 100 100"
        >
          <title>{t("healthTitle")}</title>
          <desc>{t("healthDescription")}</desc>
          <circle
            cx="50"
            cy="50"
            fill="none"
            r="38"
            stroke="currentColor"
            strokeDasharray="2 3"
            strokeWidth="10"
          />
          {healthScore !== null &&
          business.health.ring_dash_offset_percent !== null ? (
            <circle
              className="text-primary"
              cx="50"
              cy="50"
              fill="none"
              pathLength="100"
              r="38"
              stroke="currentColor"
              strokeDasharray="100"
              strokeDashoffset={business.health.ring_dash_offset_percent}
              strokeLinecap="round"
              strokeWidth="10"
              transform="rotate(-90 50 50)"
            />
          ) : null}
          <text
            className="fill-foreground text-xl font-semibold"
            dominantBaseline="middle"
            textAnchor="middle"
            x="50"
            y="50"
          >
            {healthScore === null ? "—" : formatNumber(healthScore, "en")}
          </text>
        </svg>
        <div className="min-w-0 flex-1">
          <p className="text-sm text-muted-foreground">
            {healthScore === null ? t("healthNoData") : t("healthScore")}
          </p>
          <p className="mt-1 text-sm">
            {t("risk")}: {healthStatusLabel}
          </p>
          <p className="mt-2 text-sm">
            {t("marketSize")}:{" "}
            {business.health.market_size.value === null
              ? t("notAvailable")
              : formatMoney(
                  business.health.market_size.value,
                  business.currency,
                  locale
                )}
          </p>
          {business.health.market_size.value !== null &&
          !business.health.market_size.verified ? (
            <p className="mt-1 text-xs text-muted-foreground">
              {t("unverifiedEstimate")}
            </p>
          ) : null}
        </div>
      </div>
      {healthScore === null ? (
        <p className="mt-3 text-sm text-muted-foreground">
          {t("healthMissingDescription")}
        </p>
      ) : business.health.benchmark_verified === false ? (
        <p className="mt-3 text-sm text-muted-foreground">
          {t("benchmarkEstimate")}
        </p>
      ) : null}
    </Card>
  );
}

function ActualsChart({
  business,
  locale,
  t
}: {
  business: BusinessDashboardData;
  locale: string;
  t: ReturnType<typeof useTranslations<"businessDashboard">>;
}) {
  const bars = business.charts.actuals;
  const months = new Map(
    business.actuals.months.map((month) => [month.month, month])
  );
  return (
    <Card className="p-5 sm:p-6">
      <h3 className="font-semibold">{t("actualsChartTitle")}</h3>
      <p className="mt-1 text-sm text-muted-foreground">
        {t("actualsChartDescription")}
      </p>
      {bars.length ? (
        <>
          <div
            aria-label={t("actualsChartTitle")}
            className="mt-5 flex h-44 items-end gap-2 overflow-x-auto pb-2"
            role="img"
          >
            {bars.map((bar) => {
              const month = months.get(bar.month);
              return (
                <div
                  className="flex h-full min-w-8 flex-1 items-end justify-center gap-1"
                  key={bar.month}
                >
                  <div
                    className="w-2 rounded-t bg-primary"
                    style={{ height: `${bar.revenue_height}%` }}
                    tabIndex={0}
                    title={t("chartTooltip", {
                      month: bar.month,
                      value:
                        formatAmount(month?.revenue ?? null, business.currency, locale) ??
                        t("notAvailable")
                    })}
                  />
                  <div
                    className="w-2 rounded-t bg-secondary"
                    style={{ height: `${bar.expenses_height}%` }}
                    tabIndex={0}
                    title={t("chartTooltip", {
                      month: bar.month,
                      value:
                        formatAmount(month?.expenses ?? null, business.currency, locale) ??
                        t("notAvailable")
                    })}
                  />
                </div>
              );
            })}
          </div>
          <ul className="mt-3 flex flex-wrap gap-4 text-xs text-muted-foreground">
            <li>{t("actualRevenue")}</li>
            <li>{t("actualExpenses")}</li>
          </ul>
          <table className="sr-only">
            <caption>{t("actualsChartDescription")}</caption>
            <thead>
              <tr>
                <th>{t("monthLabel")}</th>
                <th>{t("actualRevenue")}</th>
                <th>{t("actualExpenses")}</th>
              </tr>
            </thead>
            <tbody>
              {business.actuals.months.map((month) => (
                <tr key={month.month}>
                  <th>{month.month}</th>
                  <td>{formatAmount(month.revenue, business.currency, locale) ?? t("notAvailable")}</td>
                  <td>{formatAmount(month.expenses, business.currency, locale) ?? t("notAvailable")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : (
        <ChartEmpty business={business} t={t} field="actual_income" />
      )}
    </Card>
  );
}

function ChartEmpty({
  business,
  t,
  field
}: {
  business: BusinessDashboardData;
  t: ReturnType<typeof useTranslations<"businessDashboard">>;
  field: string;
}) {
  const prompt = t("aiPrompt", {
    businessName: business.business_name,
    missingFields: t(`missingFields.${field}`)
  });
  return (
    <div className="mt-4 rounded-xl border border-dashed border-border p-4">
      <p className="text-sm text-muted-foreground">{t("chartEmpty")}</p>
      <Button asChild className="mt-3" size="sm" variant="outline">
        <Link href={`/app/finadvisor?prompt=${encodeURIComponent(prompt)}`}>
          {t("askAI")}
        </Link>
      </Button>
    </div>
  );
}

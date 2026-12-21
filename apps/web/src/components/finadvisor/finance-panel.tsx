"use client";

import dynamic from "next/dynamic";
import { useEffect, useState, type FormEvent } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useSession } from "next-auth/react";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PanelLoadingSkeleton } from "@/components/ui/route-states";
import { formatMoney, formatNumber, formatPercent } from "@/lib/format";
import { type PlanCalculations } from "./plan-wizard";
import {
  ExplainNumber,
  GlossaryTerm
} from "./explain-number";

const AIChatPanel = dynamic(
  () => import("./ai-chat-panel").then((module) => module.AIChatPanel),
  { loading: () => <PanelLoadingSkeleton /> }
);

const forecastSchema = z.object({
  source: z.enum(["accounting", "plan"]),
  explanation: z.object({
    forecast: z.object({ formula: z.string(), inputs: z.record(z.string()) }),
    budget: z.object({ formula: z.string(), inputs: z.record(z.string()) })
  }),
  forecast: z.object({
    best: z.object({
      name: z.string(),
      closing_cash: z.string(),
      weeks: z.array(z.object({
        week: z.number(),
        opening_cash: z.string(),
        revenue: z.string(),
        expenses: z.string(),
        net_cash_flow: z.string(),
        closing_cash: z.string()
      }))
    }),
    expected: z.object({
      name: z.string(),
      closing_cash: z.string(),
      weeks: z.array(z.object({
        week: z.number(),
        opening_cash: z.string(),
        revenue: z.string(),
        expenses: z.string(),
        net_cash_flow: z.string(),
        closing_cash: z.string()
      }))
    }),
    worst: z.object({
      name: z.string(),
      closing_cash: z.string(),
      weeks: z.array(z.object({
        week: z.number(),
        opening_cash: z.string(),
        revenue: z.string(),
        expenses: z.string(),
        net_cash_flow: z.string(),
        closing_cash: z.string()
      }))
    })
  }),
  budget_vs_actual: z.object({
    planned_revenue: z.string(),
    actual_revenue: z.string(),
    revenue_variance: z.string(),
    revenue_variance_percent: z.string(),
    planned_expenses: z.string(),
    actual_expenses: z.string(),
    expense_variance: z.string(),
    expense_variance_percent: z.string(),
    planned_profit: z.string(),
    actual_profit: z.string(),
    profit_variance: z.string()
  })
});

const healthSchema = z.object({
  result: z.object({
    overall_score: z.string(),
    status: z.string(),
    liquidity_runway_months: z.string(),
    gross_margin_percent: z.string(),
    break_even_buffer_percent: z.string(),
    dscr: z.string(),
    payroll_ratio_percent: z.string(),
    rent_ratio_percent: z.string(),
    benchmark_verified: z.boolean()
  }),
  explanation: z.object({
    formula: z.string(),
    inputs: z.record(z.string())
  }),
  ai_explanation: z.string()
});

const pricingSchema = z.object({
  explanation: z.object({
    formula: z.string(),
    inputs: z.record(z.string())
  }),
  result: z.object({
    product_margin: z.object({
      margin_percent: z.string()
    }),
    price_change: z.object({
      profit_change: z.string()
    }),
    break_even_volume: z.object({
      break_even_units: z.string(),
      break_even_revenue: z.string()
    }),
    minimum_viable_price: z.object({
      minimum_viable_price: z.string()
    })
  })
});

type Forecast = z.infer<typeof forecastSchema>;
type Health = z.infer<typeof healthSchema>;
type Pricing = z.infer<typeof pricingSchema>;
export type FinancialAdviceContext = {
  health_check?: Health["result"];
  pricing?: Pricing["result"];
};

function chartPoints(weeks: Forecast["forecast"]["expected"]["weeks"]): string {
  const values = weeks.slice(0, 13).map((week) => Number(week.closing_cash));
  if (!values.length || values.some((value) => !Number.isFinite(value))) return "";

  const minimum = Math.min(...values);
  const range = Math.max(...values) - minimum || 1;
  return values
    .map((value, index) => {
      const x = values.length === 1 ? 65 : 2 + (index * 126) / (values.length - 1);
      const y = 36 - ((value - minimum) / range) * 32;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

export function FinancePanel({
  calculations,
  onAdviceContext
}: {
  calculations?: PlanCalculations;
  onAdviceContext?: (context: FinancialAdviceContext) => void;
}) {
  const t = useTranslations("finadvisor.finance");
  const errors = useTranslations("errors");
  const locale = useLocale();
  const { data: session } = useSession();
  const [forecast, setForecast] = useState<Forecast>();
  const [health, setHealth] = useState<Health>();
  const [pricing, setPricing] = useState<Pricing>();
  const [isLoadingForecast, setIsLoadingForecast] = useState(true);
  const [isLoadingHealth, setIsLoadingHealth] = useState(false);
  const [isLoadingPricing, setIsLoadingPricing] = useState(false);
  const [errorKey, setErrorKey] = useState<string>();
  const [healthPayload, setHealthPayload] = useState({
    cash_balance: "",
    monthly_revenue: "",
    monthly_fixed_costs: "",
    annual_operating_cash_flow: "",
    annual_debt_service: "",
    monthly_payroll: "",
    monthly_rent: ""
  });
  const [pricingPayload, setPricingPayload] = useState({
    selling_price: "",
    variable_cost_per_unit: "",
    fixed_costs: "",
    units: "",
    proposed_price: "",
    target_profit: ""
  });

  useEffect(() => {
    let active = true;
    const accessToken = session?.accessToken;
    if (!accessToken) {
      setIsLoadingForecast(false);
      setErrorKey("planSessionRequired");
      return;
    }
    setIsLoadingForecast(true);
    setErrorKey(undefined);
    void fetch("/api/calc/cashflow-forecast", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${accessToken}`
      },
      body: JSON.stringify({})
    }).then(async (response) => {
      if (!response.ok) {
        throw new Error("forecast");
      }
      const parsed = forecastSchema.parse(await response.json());
      if (active) setForecast(parsed);
    }).catch((error) => {
      if (active) {
        setErrorKey(error instanceof TypeError ? "calculatorUnavailable" : "calculationFailed");
      }
    }).finally(() => {
      if (active) setIsLoadingForecast(false);
    });
    return () => { active = false; };
  }, [session?.accessToken]);

  async function calculateHealth(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session?.accessToken) {
      setErrorKey("planSessionRequired");
      return;
    }
    setIsLoadingHealth(true);
    setErrorKey(undefined);
    try {
      const response = await fetch("/api/calc/health-check", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${session.accessToken}`
        },
        body: JSON.stringify({
          sector_id: "restaurant_cafe",
          locale,
          ...healthPayload,
          monthly_burn: healthPayload.monthly_fixed_costs
        })
      });
      if (!response.ok) throw new Error("health");
      const parsed = healthSchema.parse(await response.json());
      setHealth(parsed);
      onAdviceContext?.({ health_check: parsed.result });
    } catch (error) {
      setErrorKey(error instanceof TypeError ? "calculatorUnavailable" : "calculationFailed");
    } finally {
      setIsLoadingHealth(false);
    }
  }

  async function calculatePricing(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session?.accessToken) {
      setErrorKey("planSessionRequired");
      return;
    }
    setIsLoadingPricing(true);
    setErrorKey(undefined);
    try {
      const response = await fetch("/api/calc/pricing-margin", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${session.accessToken}`
        },
        body: JSON.stringify(pricingPayload)
      });
      if (!response.ok) throw new Error("pricing");
      const parsed = pricingSchema.parse(await response.json());
      setPricing(parsed);
      onAdviceContext?.({ pricing: parsed.result });
    } catch (error) {
      setErrorKey(error instanceof TypeError ? "calculatorUnavailable" : "calculationFailed");
    } finally {
      setIsLoadingPricing(false);
    }
  }

  const scenarioKeys = ["best", "expected", "worst"] as const;

  return (
    <div className="space-y-6">
      <Card className="p-5 sm:p-8">
        <p className="text-sm font-semibold uppercase tracking-[0.16em] text-primary">{t("eyebrow")}</p>
        <h2 className="mt-2 text-2xl font-semibold">{t("title")}</h2>
        {errorKey ? <p className="mt-4 text-sm text-destructive" role="alert">{errors(errorKey)}</p> : null}

        {health ? (
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="bg-primary/5 p-5">
              <p className="text-sm text-muted-foreground">
                <GlossaryTerm term="overall">{t("health.overall")}</GlossaryTerm>
              </p>
              <p className="mt-2 text-3xl font-semibold">
                {formatNumber(health.result.overall_score, locale)}
              </p>
              <p className="mt-1 text-sm">{health.result.status}</p>
              <ExplainNumber
                explanation={health.explanation}
                label={t("health.overall")}
                value={health.result.overall_score}
              />
            </Card>
            {[
              {
                key: "runway",
                value: health.result.liquidity_runway_months,
                glossary: "runway" as const,
                formatValue: (value: string) => formatNumber(value, locale)
              },
              {
                key: "grossMargin",
                value: health.result.gross_margin_percent,
                glossary: "grossMargin" as const,
                formatValue: (value: string) => formatPercent(value, locale)
              },
              {
                key: "breakEvenBuffer",
                value: health.result.break_even_buffer_percent,
                glossary: "breakEvenBuffer" as const,
                formatValue: (value: string) => formatPercent(value, locale)
              },
              {
                key: "dscr",
                value: health.result.dscr,
                glossary: "dscr" as const,
                formatValue: (value: string) => formatNumber(value, locale)
              },
              {
                key: "payrollRatio",
                value: health.result.payroll_ratio_percent,
                glossary: "payrollRatio" as const,
                formatValue: (value: string) => formatPercent(value, locale)
              },
              {
                key: "rentRatio",
                value: health.result.rent_ratio_percent,
                glossary: "rentRatio" as const,
                formatValue: (value: string) => formatPercent(value, locale)
              }
            ].map(({ key, value, glossary, formatValue }) => (
              <Card className="p-5" key={key}>
                <p className="text-sm text-muted-foreground">
                  <GlossaryTerm term={glossary}>
                    {t(`health.${key}`)}
                  </GlossaryTerm>
                </p>
                <p className="mt-2 text-xl font-semibold">{formatValue(value)}</p>
                <ExplainNumber
                  explanation={health.explanation}
                  label={t(`health.${key}`)}
                  value={formatValue(value)}
                />
              </Card>
            ))}
            <p className="sm:col-span-2 lg:col-span-4 text-sm leading-6 text-muted-foreground">
              {health.ai_explanation}
              {!health.result.benchmark_verified ? ` ${t("health.estimate")}` : ""}
            </p>
          </div>
        ) : (
          <div className="mt-6 rounded-xl border border-dashed border-border p-5">
            <p className="text-sm text-muted-foreground">{t("health.empty")}</p>
          </div>
        )}

        <form className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4" onSubmit={calculateHealth}>
          {([
            ["cashBalance", "cash_balance"],
            ["monthlyRevenue", "monthly_revenue"],
            ["monthlyFixedCosts", "monthly_fixed_costs"],
            ["annualCashFlow", "annual_operating_cash_flow"],
            ["annualDebtService", "annual_debt_service"],
            ["monthlyPayroll", "monthly_payroll"],
            ["monthlyRent", "monthly_rent"]
          ] as const).map(([label, key]) => (
            <div className="space-y-2" key={key}>
              <label className="text-sm font-medium" htmlFor={`health-${key}`}>{t(`health.${label}`)}</label>
              <Input
                id={`health-${key}`}
                min="0"
                required
                step="0.01"
                type="number"
                value={healthPayload[key]}
                onChange={(event) => setHealthPayload((current) => ({ ...current, [key]: event.target.value }))}
              />
            </div>
          ))}
          <Button className="sm:col-span-2 lg:col-span-4" disabled={isLoadingHealth} type="submit">
            {isLoadingHealth ? t("health.loading") : t("health.calculate")}
          </Button>
        </form>
      </Card>

      <Card className="p-5 sm:p-8">
        <h2 className="text-xl font-semibold">{t("cashFlow.title")}</h2>
        {isLoadingForecast ? <PanelLoadingSkeleton /> : null}
        {!isLoadingForecast && !forecast ? (
          <p className="mt-5 rounded-xl border border-dashed border-border p-5 text-sm text-muted-foreground">
            {t("cashFlow.empty")}
          </p>
        ) : null}
        {forecast ? (
          <>
            <p className="mt-2 text-sm text-muted-foreground">{t(`cashFlow.source.${forecast.source}`)}</p>
            <div className="mt-5 grid gap-3 lg:grid-cols-3">
              {scenarioKeys.map((key) => {
                const scenario = forecast.forecast[key];
                return (
                  <div className="rounded-xl border border-border p-4" key={key}>
                    <p className="text-sm font-semibold">{t(`cashFlow.scenarios.${key}`)}</p>
                    <p className="mt-2 text-2xl font-semibold">
                      <GlossaryTerm term="cash">
                        {formatMoney(scenario.closing_cash, "UZS", locale)}
                      </GlossaryTerm>
                    </p>
                    <ExplainNumber
                      explanation={forecast.explanation.forecast}
                      label={`${t(`cashFlow.scenarios.${key}`)} · ${t("cashFlow.closingCash")}`}
                      value={formatMoney(scenario.closing_cash, "UZS", locale)}
                    />
                    <svg aria-label={t(`cashFlow.scenarios.${key}`)} className="mt-4 h-16 w-full" role="img" viewBox="0 0 130 40">
                      <polyline
                        fill="none"
                        points={chartPoints(scenario.weeks)}
                        stroke="currentColor"
                        strokeWidth="2"
                        vectorEffect="non-scaling-stroke"
                      />
                    </svg>
                    <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
                      {scenario.weeks.slice(0, 13).map((week) => (
                        <span className="flex items-center gap-1" key={week.week}>
                          {t("cashFlow.week")} {week.week}: {formatMoney(week.closing_cash, "UZS", locale)}
                          <ExplainNumber
                            explanation={forecast.explanation.forecast}
                            label={`${t("cashFlow.week")} ${week.week} · ${t("cashFlow.closingCash")}`}
                            value={formatMoney(week.closing_cash, "UZS", locale)}
                          />
                        </span>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
            <div className="mt-6 overflow-x-auto">
              <table className="w-full min-w-[680px] text-left text-sm">
                <thead className="text-muted-foreground">
                  <tr>
                    <th className="pb-3 font-medium">{t("budget.metric")}</th>
                    <th className="pb-3 font-medium">{t("budget.planned")}</th>
                    <th className="pb-3 font-medium">{t("budget.actual")}</th>
                    <th className="pb-3 font-medium">{t("budget.variance")}</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    ["revenue", forecast.budget_vs_actual.planned_revenue, forecast.budget_vs_actual.actual_revenue, forecast.budget_vs_actual.revenue_variance],
                    ["expenses", forecast.budget_vs_actual.planned_expenses, forecast.budget_vs_actual.actual_expenses, forecast.budget_vs_actual.expense_variance],
                    ["profit", forecast.budget_vs_actual.planned_profit, forecast.budget_vs_actual.actual_profit, forecast.budget_vs_actual.profit_variance]
                  ].map(([label, planned, actual, variance]) => (
                    <tr className="border-t border-border" key={label}>
                      <td className="py-3 font-medium">{t(`budget.${label}`)}</td>
                      <td className="py-3">
                        {formatMoney(planned, "UZS", locale)}
                        <ExplainNumber
                          explanation={forecast.explanation.budget}
                          label={`${t(`budget.planned`)} · ${t(`budget.${label}`)}`}
                          value={formatMoney(planned, "UZS", locale)}
                        />
                      </td>
                      <td className="py-3">
                        {formatMoney(actual, "UZS", locale)}
                        <ExplainNumber
                          explanation={forecast.explanation.budget}
                          label={`${t(`budget.actual`)} · ${t(`budget.${label}`)}`}
                          value={formatMoney(actual, "UZS", locale)}
                        />
                      </td>
                      <td className="py-3">
                        {formatMoney(variance, "UZS", locale)}
                        <ExplainNumber
                          explanation={forecast.explanation.budget}
                          label={`${t(`budget.variance`)} · ${t(`budget.${label}`)}`}
                          value={formatMoney(variance, "UZS", locale)}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
      </Card>

      <Card className="p-5 sm:p-8">
        <h2 className="text-xl font-semibold">{t("pricing.title")}</h2>
        {pricing ? (
          <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                key: "margin",
                value: pricing.result.product_margin.margin_percent,
                glossary: "grossMargin" as const,
                formatValue: (value: string) => formatPercent(value, locale)
              },
              {
                key: "profitChange",
                value: pricing.result.price_change.profit_change,
                glossary: "profit" as const,
                formatValue: (value: string) => formatMoney(value, "UZS", locale)
              },
              {
                key: "breakEvenUnits",
                value: pricing.result.break_even_volume.break_even_units,
                glossary: "breakEvenUnits" as const,
                formatValue: (value: string) => formatNumber(value, locale)
              },
              {
                key: "minimumPrice",
                value: pricing.result.minimum_viable_price.minimum_viable_price,
                glossary: "minimumPrice" as const,
                formatValue: (value: string) => formatMoney(value, "UZS", locale)
              }
            ].map(({ key, value, glossary, formatValue }) => (
              <Card className="p-4" key={key}>
                <p className="text-sm text-muted-foreground">
                  <GlossaryTerm term={glossary}>
                    {t(`pricing.${key}`)}
                  </GlossaryTerm>
                </p>
                <p className="mt-2 text-lg font-semibold">{formatValue(value)}</p>
                <ExplainNumber
                  explanation={pricing.explanation}
                  label={t(`pricing.${key}`)}
                  value={formatValue(value)}
                />
              </Card>
            ))}
          </div>
        ) : (
          <p className="mt-5 text-sm text-muted-foreground">{t("pricing.empty")}</p>
        )}
        <form className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3" onSubmit={calculatePricing}>
          {([
            ["sellingPrice", "selling_price"],
            ["variableCost", "variable_cost_per_unit"],
            ["fixedCosts", "fixed_costs"],
            ["units", "units"],
            ["proposedPrice", "proposed_price"],
            ["targetProfit", "target_profit"]
          ] as const).map(([label, key]) => (
            <div className="space-y-2" key={key}>
              <label className="text-sm font-medium" htmlFor={`pricing-${key}`}>{t(`pricing.${label}`)}</label>
              <Input
                id={`pricing-${key}`}
                min="0"
                required
                step="0.01"
                type="number"
                value={pricingPayload[key]}
                onChange={(event) => setPricingPayload((current) => ({ ...current, [key]: event.target.value }))}
              />
            </div>
          ))}
          <Button className="sm:col-span-2 lg:col-span-3" disabled={isLoadingPricing} type="submit">
            {isLoadingPricing ? t("pricing.loading") : t("pricing.calculate")}
          </Button>
        </form>
      </Card>

      <AIChatPanel calculations={calculations} />
    </div>
  );
}

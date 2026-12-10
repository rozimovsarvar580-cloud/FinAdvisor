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
import { type PlanCalculations } from "./plan-wizard";

const AIChatPanel = dynamic(
  () => import("./ai-chat-panel").then((module) => module.AIChatPanel),
  { loading: () => <PanelLoadingSkeleton /> }
);

const forecastSchema = z.object({
  source: z.enum(["accounting", "plan"]),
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
  ai_explanation: z.string()
});

const pricingSchema = z.object({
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

export function FinancePanel({
  calculations
}: {
  calculations?: PlanCalculations;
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
    cash_balance: "1000000",
    monthly_revenue: "5000000",
    monthly_fixed_costs: "3000000",
    annual_operating_cash_flow: "24000000",
    annual_debt_service: "12000000",
    monthly_payroll: "1500000",
    monthly_rent: "1000000"
  });
  const [pricingPayload, setPricingPayload] = useState({
    selling_price: "100000",
    variable_cost_per_unit: "60000",
    fixed_costs: "5000000",
    units: "100",
    proposed_price: "110000",
    target_profit: "5000000"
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
      setHealth(healthSchema.parse(await response.json()));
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
      setPricing(pricingSchema.parse(await response.json()));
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
        {errorKey ? <p className="mt-4 text-sm text-red-600" role="alert">{errors(errorKey)}</p> : null}

        {health ? (
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="bg-primary/5 p-5">
              <p className="text-sm text-muted-foreground">{t("health.overall")}</p>
              <p className="mt-2 text-3xl font-semibold">{health.result.overall_score}</p>
              <p className="mt-1 text-sm">{health.result.status}</p>
            </Card>
            {[
              ["runway", health.result.liquidity_runway_months],
              ["grossMargin", health.result.gross_margin_percent],
              ["breakEvenBuffer", health.result.break_even_buffer_percent],
              ["dscr", health.result.dscr]
            ].map(([label, value]) => (
              <Card className="p-5" key={label}>
                <p className="text-sm text-muted-foreground">{t(`health.${label}`)}</p>
                <p className="mt-2 text-xl font-semibold">{value}</p>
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
                    <p className="mt-2 text-2xl font-semibold">{scenario.closing_cash}</p>
                    <svg aria-label={t(`cashFlow.scenarios.${key}`)} className="mt-4 h-16 w-full" role="img" viewBox="0 0 130 40">
                      <polyline
                        fill="none"
                        points="0,28 10,26 20,24 30,27 40,21 50,23 60,18 70,20 80,16 90,18 100,13 110,15 120,10 130,12"
                        stroke="currentColor"
                        strokeWidth="2"
                        vectorEffect="non-scaling-stroke"
                      />
                    </svg>
                    <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
                      {scenario.weeks.slice(0, 13).map((week) => (
                        <span key={week.week}>{t("cashFlow.week")} {week.week}: {week.closing_cash}</span>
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
                      <td className="py-3">{planned}</td>
                      <td className="py-3">{actual}</td>
                      <td className="py-3">{variance}</td>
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
              ["margin", pricing.result.product_margin.margin_percent],
              ["profitChange", pricing.result.price_change.profit_change],
              ["breakEvenUnits", pricing.result.break_even_volume.break_even_units],
              ["minimumPrice", pricing.result.minimum_viable_price.minimum_viable_price]
            ].map(([label, value]) => (
              <Card className="p-4" key={label}>
                <p className="text-sm text-muted-foreground">{t(`pricing.${label}`)}</p>
                <p className="mt-2 text-lg font-semibold">{value}</p>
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

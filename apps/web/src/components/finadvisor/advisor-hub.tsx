"use client";

import dynamic from "next/dynamic";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent
} from "react";
import { useLocale, useTranslations } from "next-intl";
import { useSession } from "next-auth/react";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PanelLoadingSkeleton } from "@/components/ui/route-states";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

import type { FinancialAdviceContext } from "./finance-panel";
import type { PlanCalculations } from "./plan-wizard";

const FinancePanel = dynamic(
  () => import("./finance-panel").then((module) => module.FinancePanel),
  { loading: () => <PanelLoadingSkeleton /> }
);

const reportSchema = z.object({
  id: z.string(),
  type: z.string(),
  input: z.unknown(),
  output: z.unknown(),
  sources: z.array(z.unknown()).default([]),
  assumptions: z.array(z.unknown()).default([]),
  created_at: z.string().optional()
});
const reportListSchema = z.object({ items: z.array(reportSchema) });
const growthPlanResponseSchema = z.object({
  id: z.string(),
  output: z.object({
    mode: z.enum(["start_business", "grow_business"]),
    start_date: z.string(),
    end_date: z.string(),
    summary: z.string(),
    source_report_ids: z.record(z.string()),
    actions: z.array(
      z.object({
        id: z.string(),
        phase: z.enum(["validation", "launch", "growth"]),
        day: z.number().int(),
        due_date: z.string(),
        category: z.string(),
        title: z.string(),
        action: z.string(),
        responsible_role: z.string(),
        metric: z.string(),
        status: z.enum(["not_started", "in_progress", "blocked", "completed"]),
        progress_note: z.string().nullable().optional()
      })
    ),
    weekly_reviews: z.array(
      z.object({
        week_start: z.string(),
        wins: z.array(z.string()),
        blockers: z.array(z.string()),
        next_week_focus: z.string(),
        metric_observations: z.array(
          z.object({ metric: z.string(), observed_value: z.string() })
        )
      })
    )
  })
});
const feedbackImportSchema = z.object({
  id: z.string(),
  item_count: z.number().int().nonnegative()
});
const feedbackImportListSchema = z.object({
  items: z.array(
    z.object({
      id: z.string(),
      item_count: z.number().int().nonnegative(),
      source_format: z.enum(["text", "csv"])
    })
  )
});
const competitorListSchema = z.object({
  items: z.array(z.object({ id: z.string(), name: z.string(), offer: z.string() }))
});
const feedbackAdviceSchema = z.object({
  import_id: z.string(),
  analysis: z.record(z.string(), z.unknown()),
  actions: z.array(z.record(z.string(), z.unknown()))
});

const hubTabs = ["finance", "market", "competitors", "customers", "growth"] as const;
type HubTab = (typeof hubTabs)[number];
type AdvisorReport = z.infer<typeof reportSchema>;
type GrowthPlan = z.infer<typeof growthPlanResponseSchema>;
type FeedbackAdvice = z.infer<typeof feedbackAdviceSchema>;

const fieldClassName =
  "w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-60";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function stringsFromValue(value: unknown): string[] {
  if (typeof value === "string") return value ? [value] : [];
  if (typeof value === "number" || typeof value === "boolean") return [String(value)];
  if (Array.isArray(value)) return value.flatMap(stringsFromValue);
  if (isRecord(value)) return Object.values(value).flatMap(stringsFromValue);
  return [];
}

function localDateValue(): string {
  const today = new Date();
  const year = today.getFullYear();
  const month = String(today.getMonth() + 1).padStart(2, "0");
  const day = String(today.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function AdvisorHub({
  calculations
}: {
  calculations?: PlanCalculations;
}) {
  const t = useTranslations("advisorHub");
  const locale = useLocale();
  const { data: session } = useSession();
  const [activeTab, setActiveTab] = useState<HubTab>("finance");
  const [history, setHistory] = useState<AdvisorReport[]>([]);
  const [selectedReport, setSelectedReport] = useState<AdvisorReport>();
  const [growthPlan, setGrowthPlan] = useState<GrowthPlan>();
  const [feedbackAdvice, setFeedbackAdvice] = useState<FeedbackAdvice>();
  const [feedbackImportId, setFeedbackImportId] = useState("");
  const [feedbackImports, setFeedbackImports] = useState<
    z.infer<typeof feedbackImportListSchema>["items"]
  >([]);
  const [competitors, setCompetitors] = useState<
    z.infer<typeof competitorListSchema>["items"]
  >([]);
  const [selectedCompetitorIds, setSelectedCompetitorIds] = useState<string[]>([]);
  const [feedbackContent, setFeedbackContent] = useState("");
  const [feedbackFormat, setFeedbackFormat] = useState<"text" | "csv">("text");
  const [growthMode, setGrowthMode] = useState<"start_business" | "grow_business">(
    "start_business"
  );
  const [growthStartDate, setGrowthStartDate] = useState(localDateValue);
  const [growthContext, setGrowthContext] = useState("");
  const [reviewDate, setReviewDate] = useState("");
  const [reviewFocus, setReviewFocus] = useState("");
  const [reviewWins, setReviewWins] = useState("");
  const [reviewBlockers, setReviewBlockers] = useState("");
  const [reviewMetric, setReviewMetric] = useState("");
  const [reviewMetricValue, setReviewMetricValue] = useState("");
  const [status, setStatus] = useState<"loading" | "ready" | "saving">("loading");
  const [error, setError] = useState<string>();
  const [notice, setNotice] = useState<string>();
  const tabListRef = useRef<HTMLDivElement>(null);

  const [marketFields, setMarketFields] = useState({
    sector: "",
    location: "",
    target_customer: "",
    offer: ""
  });
  const [competitorFields, setCompetitorFields] = useState({
    business_name: "",
    location: "",
    offer: ""
  });
  const [financeContext, setFinanceContext] = useState<FinancialAdviceContext>({});

  const accessToken = session?.accessToken;
  const hasGrowthSource =
    history.some((report) =>
      ["financial_management", "market_brief", "competitor_advice"].includes(
        report.type
      )
    ) || Boolean(feedbackImportId);

  const apiRequest = useCallback(
    async (path: string, init?: RequestInit): Promise<Response> => {
      if (!accessToken) throw new Error("session");
      const headers = new Headers(init?.headers);
      headers.set("Authorization", `Bearer ${accessToken}`);
      if (init?.body && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
      }
      return fetch(path, { ...init, headers, cache: "no-store" });
    },
    [accessToken]
  );

  async function refreshHistory() {
    const response = await apiRequest("/api/advisor/reports");
    if (!response.ok) throw new Error("history");
    const parsed = reportListSchema.parse(await response.json());
    setHistory(parsed.items);
    return parsed.items;
  }

  useEffect(() => {
    let active = true;
    if (!accessToken) {
      setStatus("ready");
      setError("session");
      return () => {
        active = false;
      };
    }
    setStatus("loading");
    setError(undefined);
    void Promise.all([
      apiRequest("/api/advisor/reports"),
      apiRequest("/api/advisor/competitors"),
      apiRequest("/api/feedback/imports")
    ])
      .then(async ([reportsResponse, competitorsResponse, importsResponse]) => {
        if (!reportsResponse.ok || !competitorsResponse.ok || !importsResponse.ok) {
          throw new Error("load");
        }
        const [reportsBody, competitorsBody, importsBody] = await Promise.all([
          reportsResponse.json(),
          competitorsResponse.json(),
          importsResponse.json()
        ]);
        const parsedReports = reportListSchema.parse(reportsBody);
        const parsedCompetitors = competitorListSchema.parse(competitorsBody);
        const parsedImports = feedbackImportListSchema.parse(importsBody);
        if (active) {
          setHistory(parsedReports.items);
          setCompetitors(parsedCompetitors.items);
          setFeedbackImports(parsedImports.items);
        }
      })
      .catch((cause: unknown) => {
        if (!active) return;
        if (cause instanceof z.ZodError || cause instanceof SyntaxError) {
          setError("invalidResponse");
        } else if (cause instanceof TypeError) {
          setError("unavailable");
        } else {
          setError("loadFailed");
        }
      })
      .finally(() => {
        if (active) setStatus("ready");
      });
    return () => {
      active = false;
    };
  }, [accessToken, apiRequest]);

  function handleTabKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (!(event.target instanceof HTMLButtonElement)) return;
    const tabs = Array.from(
      tabListRef.current?.querySelectorAll<HTMLButtonElement>('[role="tab"]') ?? []
    );
    const index = tabs.indexOf(event.target);
    if (index < 0) return;
    let nextIndex = index;
    if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = tabs.length - 1;
    else if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      nextIndex =
        (index + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
    } else return;
    event.preventDefault();
    tabs[nextIndex].focus();
    setActiveTab(hubTabs[nextIndex]);
  }

  function beginRequest() {
    setError(undefined);
    setNotice(undefined);
    setStatus("saving");
  }

  async function handleRequestError(cause: unknown) {
    if (cause instanceof TypeError) {
      setError("unavailable");
    } else if (cause instanceof z.ZodError || cause instanceof SyntaxError) {
      setError("invalidResponse");
    } else if (cause instanceof Error && cause.message === "session") {
      setError("session");
    } else {
      setError("requestFailed");
    }
  }

  async function submitReport(
    path: string,
    payload: Record<string, unknown>,
    expected: "report" | "growth"
  ) {
    beginRequest();
    try {
      const response = await apiRequest(path, {
        method: "POST",
        body: JSON.stringify(payload)
      });
      if (!response.ok) {
        if (response.status === 403 || response.status === 429) setError("planLimit");
        else setError("requestFailed");
        return;
      }
      const raw: unknown = await response.json();
      if (expected === "report") {
        const parsed = reportSchema.parse(raw);
        setSelectedReport(parsed);
        setGrowthPlan(undefined);
      } else {
        const parsed = growthPlanResponseSchema.parse(raw);
        setGrowthPlan(parsed);
        setSelectedReport(undefined);
      }
      await refreshHistory();
      setNotice("created");
    } catch (cause) {
      await handleRequestError(cause);
    } finally {
      setStatus("ready");
    }
  }

  async function submitMarket(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await submitReport("/api/advisor/market-brief", { ...marketFields, locale }, "report");
  }

  async function submitFinanceReport() {
    await submitReport(
      "/api/advisor/financial-management",
      { ...financeContext, locale },
      "report"
    );
  }

  async function submitCompetitors(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await submitReport(
      "/api/advisor/competitors/compare-advice",
      {
        ...competitorFields,
        locale,
        competitor_ids: selectedCompetitorIds
      },
      "report"
    );
  }

  async function submitFeedback(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    beginRequest();
    try {
      let importId = feedbackImportId;
      if (feedbackContent.trim()) {
        const importResponse = await apiRequest("/api/feedback/import", {
          method: "POST",
          body: JSON.stringify({
            source_format: feedbackFormat,
            content: feedbackContent
          })
        });
        if (!importResponse.ok) {
          setError(importResponse.status === 403 ? "planLimit" : "requestFailed");
          return;
        }
        const imported = feedbackImportSchema.parse(await importResponse.json());
        importId = imported.id;
        setFeedbackContent("");
        setFeedbackImportId(imported.id);
        setFeedbackImports((current) => [
          { id: imported.id, item_count: imported.item_count, source_format: feedbackFormat },
          ...current.filter((item) => item.id !== imported.id)
        ]);
      }
      if (!importId) {
        setError("feedbackRequired");
        return;
      }
      const adviceResponse = await apiRequest(
        `/api/feedback/imports/${encodeURIComponent(importId)}/improvement-advice`,
        {
          method: "POST",
          body: JSON.stringify({ locale })
        }
      );
      if (!adviceResponse.ok) {
        setError(
          adviceResponse.status === 403 || adviceResponse.status === 429
            ? "planLimit"
            : "requestFailed"
        );
        return;
      }
      const body: unknown = await adviceResponse.json();
      if (!isRecord(body) || !isRecord(body.advice)) throw new SyntaxError();
      setFeedbackAdvice(feedbackAdviceSchema.parse(body.advice));
      setSelectedReport(undefined);
      setGrowthPlan(undefined);
      setNotice("created");
    } catch (cause) {
      await handleRequestError(cause);
    } finally {
      setStatus("ready");
    }
  }

  async function createGrowthPlan(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const latest = history;
    const sourceId = (type: string) => latest.find((item) => item.type === type)?.id;
    const financeReportId = sourceId("financial_management");
    const marketReportId = sourceId("market_brief");
    const competitorReportId = sourceId("competitor_advice");
    await submitReport(
      "/api/advisor/growth-plans",
      {
        mode: growthMode,
        locale,
        start_date: growthStartDate,
        finance_report_id: financeReportId,
        market_report_id: marketReportId,
        competitor_report_id: competitorReportId,
        feedback_import_id: feedbackImportId || undefined,
        responsible_roles: ["owner", "manager"],
        business_context: growthContext || undefined
      },
      "growth"
    );
  }

  async function updateAction(actionId: string, nextStatus: string) {
    if (!growthPlan) return;
    beginRequest();
    try {
      const response = await apiRequest(
        `/api/advisor/growth-plans/${encodeURIComponent(growthPlan.id)}/actions/${encodeURIComponent(actionId)}`,
        {
          method: "PATCH",
          body: JSON.stringify({ status: nextStatus })
        }
      );
      if (!response.ok) throw new Error("update");
      setGrowthPlan(growthPlanResponseSchema.parse(await response.json()));
      setNotice("updated");
    } catch (cause) {
      await handleRequestError(cause);
    } finally {
      setStatus("ready");
    }
  }

  async function submitReview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!growthPlan) return;
    const weekday = new Date(`${reviewDate}T00:00:00`).getDay();
    if (weekday !== 1) {
      setError("weeklyReviewMonday");
      return;
    }
    if (
      reviewDate < growthPlan.output.start_date ||
      reviewDate > growthPlan.output.end_date
    ) {
      setError("reviewOutsidePlan");
      return;
    }
    if (Boolean(reviewMetric) !== Boolean(reviewMetricValue)) {
      setError("metricObservationIncomplete");
      return;
    }
    beginRequest();
    try {
      const response = await apiRequest(
        `/api/advisor/growth-plans/${encodeURIComponent(growthPlan.id)}/weekly-reviews`,
        {
          method: "POST",
          body: JSON.stringify({
            week_start: reviewDate,
            wins: reviewWins ? [reviewWins] : [],
            blockers: reviewBlockers ? [reviewBlockers] : [],
            next_week_focus: reviewFocus,
            metric_observations:
              reviewMetric && reviewMetricValue
                ? [{ metric: reviewMetric, observed_value: reviewMetricValue }]
                : []
          })
        }
      );
      if (!response.ok) throw new Error("review");
      setGrowthPlan(growthPlanResponseSchema.parse(await response.json()));
      setReviewFocus("");
      setReviewWins("");
      setReviewBlockers("");
      setReviewMetric("");
      setReviewMetricValue("");
      setNotice("updated");
    } catch (cause) {
      await handleRequestError(cause);
    } finally {
      setStatus("ready");
    }
  }

  async function exportReport(format: "pdf" | "markdown") {
    if (!selectedReport) return;
    beginRequest();
    try {
      const response = await apiRequest(
        `/api/advisor/reports/${encodeURIComponent(selectedReport.id)}/${format}?locale=${locale}`
      );
      if (!response.ok) throw new Error("export");
      const blob = await response.blob();
      const fileUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = fileUrl;
      anchor.download = `advisor-report.${format === "markdown" ? "md" : "pdf"}`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(fileUrl);
      setNotice("exported");
    } catch (cause) {
      await handleRequestError(cause);
    } finally {
      setStatus("ready");
    }
  }

  async function selectHistoryReport(reportId: string) {
    if (!reportId) {
      setSelectedReport(undefined);
      return;
    }
    const report = history.find((item) => item.id === reportId);
    if (report) {
      setSelectedReport(report);
      setGrowthPlan(undefined);
      setFeedbackAdvice(undefined);
    }
  }

  const hasRequestState = status === "loading" || status === "saving";

  return (
    <div className="space-y-5">
      <div>
        <p className="text-sm font-semibold uppercase tracking-[0.16em] text-primary">
          {t("eyebrow")}
        </p>
        <h2 className="mt-1 text-2xl font-semibold">{t("title")}</h2>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-muted-foreground">
          {t("description")}
        </p>
      </div>
      <div
        aria-label={t("navigationLabel")}
        className="flex flex-wrap gap-2"
        onKeyDown={handleTabKeyDown}
        ref={tabListRef}
        role="tablist"
      >
        {hubTabs.map((tab) => (
          <button
            aria-controls="advisor-hub-panel"
            aria-selected={activeTab === tab}
            className={cn(
              "rounded-lg border px-3 py-2 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
              activeTab === tab
                ? "border-primary bg-primary/10 text-primary"
                : "border-border bg-card text-muted-foreground hover:bg-muted hover:text-foreground"
            )}
            id={`advisor-hub-tab-${tab}`}
            key={tab}
            onClick={() => setActiveTab(tab)}
            role="tab"
            tabIndex={activeTab === tab ? 0 : -1}
            type="button"
          >
            {t(`tabs.${tab}`)}
          </button>
        ))}
      </div>
      <section
        aria-busy={hasRequestState}
        aria-labelledby={`advisor-hub-tab-${activeTab}`}
        className="space-y-5"
        id="advisor-hub-panel"
        role="tabpanel"
        tabIndex={0}
      >
        {error ? (
          <div
            className="rounded-lg border border-destructive/40 bg-destructive/5 p-3 text-sm text-destructive"
            role="alert"
          >
            <p>{t(`errors.${error}`)}</p>
            {error === "planLimit" ? (
              <Link className="mt-2 inline-block font-semibold underline" href="/app/billing">
                {t("upgrade")}
              </Link>
            ) : null}
          </div>
        ) : null}
        {notice ? (
          <p aria-live="polite" className="text-sm text-muted-foreground">
            {t(`notices.${notice}`)}
          </p>
        ) : null}
        {status === "loading" ? (
          <Card className="p-5">
            <p role="status">{t("loading")}</p>
          </Card>
        ) : null}
        {activeTab === "finance" ? (
          <div className="space-y-4">
            <Card className="p-4 sm:p-6">
              <p className="mb-4 text-sm text-muted-foreground">
                {t("examples.finance")}
              </p>
              <FinancePanel
                calculations={calculations}
                onAdviceContext={(context) =>
                  setFinanceContext((current) => ({ ...current, ...context }))
                }
              />
              <Button
                className="mt-4"
                disabled={hasRequestState || Object.keys(financeContext).length === 0}
                onClick={() => void submitFinanceReport()}
                type="button"
              >
                {status === "saving" ? t("generating") : t("saveFinanceReport")}
              </Button>
            </Card>
          </div>
        ) : null}
        {activeTab === "market" ? (
          <Card className="p-4 sm:p-6">
            <form className="space-y-4" onSubmit={submitMarket}>
              <p className="text-sm text-muted-foreground">{t("examples.market")}</p>
              <div className="grid gap-4 sm:grid-cols-2">
                {(["sector", "location", "target_customer", "offer"] as const).map(
                  (field) => (
                    <label className="space-y-1.5 text-sm font-medium" key={field}>
                      {t(`fields.${field}`)}
                      <Input
                        disabled={hasRequestState}
                        maxLength={field === "offer" ? 500 : 300}
                        minLength={2}
                        onChange={(event) =>
                          setMarketFields((current) => ({
                            ...current,
                            [field]: event.target.value
                          }))
                        }
                        required
                        value={marketFields[field]}
                      />
                    </label>
                  )
                )}
              </div>
              <Button disabled={hasRequestState} type="submit">
                {status === "saving" ? t("generating") : t("generate")}
              </Button>
            </form>
          </Card>
        ) : null}
        {activeTab === "competitors" ? (
          <Card className="p-4 sm:p-6">
            <form className="space-y-4" onSubmit={submitCompetitors}>
              <p className="text-sm text-muted-foreground">
                {t("examples.competitors")}
              </p>
              <div className="grid gap-4 sm:grid-cols-2">
                {(["business_name", "location", "offer"] as const).map((field) => (
                  <label className="space-y-1.5 text-sm font-medium" key={field}>
                    {t(`fields.${field}`)}
                    <Input
                      disabled={hasRequestState}
                      maxLength={field === "offer" ? 500 : 300}
                      minLength={1}
                      onChange={(event) =>
                        setCompetitorFields((current) => ({
                          ...current,
                          [field]: event.target.value
                        }))
                      }
                      required
                      value={competitorFields[field]}
                    />
                  </label>
                ))}
              </div>
              <fieldset className="space-y-2">
                <legend className="text-sm font-medium">{t("fields.competitors")}</legend>
                {competitors.length ? (
                  competitors.map((competitor) => (
                    <label
                      className="flex items-start gap-2 rounded-lg border border-border p-3 text-sm"
                      key={competitor.id}
                    >
                      <input
                        checked={selectedCompetitorIds.includes(competitor.id)}
                        className="mt-1 accent-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        disabled={hasRequestState}
                        onChange={(event) =>
                          setSelectedCompetitorIds((current) =>
                            event.target.checked
                              ? [...current, competitor.id]
                              : current.filter((id) => id !== competitor.id)
                          )
                        }
                        type="checkbox"
                      />
                      <span>
                        <span className="block font-medium">{competitor.name}</span>
                        <span className="text-muted-foreground">{competitor.offer}</span>
                      </span>
                    </label>
                  ))
                ) : (
                  <p className="text-sm text-muted-foreground">{t("noCompetitors")}</p>
                )}
              </fieldset>
              <Button
                disabled={hasRequestState || selectedCompetitorIds.length === 0}
                type="submit"
              >
                {status === "saving" ? t("generating") : t("generate")}
              </Button>
            </form>
          </Card>
        ) : null}
        {activeTab === "customers" ? (
          <Card className="space-y-4 p-4 sm:p-6">
            <p className="text-sm text-muted-foreground">{t("examples.customers")}</p>
            <label className="block space-y-1.5 text-sm font-medium">
              {t("history.savedFeedback")}
              <select
                className={fieldClassName}
                disabled={hasRequestState}
                onChange={(event) => {
                  setFeedbackImportId(event.target.value);
                  setFeedbackAdvice(undefined);
                }}
                value={feedbackImportId}
              >
                <option value="">{t("history.noSavedFeedback")}</option>
                {feedbackImports.map((item) => (
                  <option key={item.id} value={item.id}>
                    {t("history.feedbackImport", {
                      count: item.item_count,
                      format: t(`formats.${item.source_format}`)
                    })}
                  </option>
                ))}
              </select>
            </label>
            <form className="space-y-4" onSubmit={submitFeedback}>
              <label className="space-y-1.5 text-sm font-medium">
                {t("fields.feedbackFormat")}
                <select
                  className={fieldClassName}
                  disabled={hasRequestState}
                  onChange={(event) =>
                    setFeedbackFormat(event.target.value === "csv" ? "csv" : "text")
                  }
                  value={feedbackFormat}
                >
                  <option value="text">{t("formats.text")}</option>
                  <option value="csv">{t("formats.csv")}</option>
                </select>
              </label>
              <label className="block space-y-1.5 text-sm font-medium">
                {t("fields.feedbackContent")}
                <textarea
                  className={fieldClassName}
                  disabled={hasRequestState}
                  maxLength={250000}
                  minLength={1}
                  onChange={(event) => setFeedbackContent(event.target.value)}
                  required={!feedbackImportId}
                  rows={7}
                  value={feedbackContent}
                />
              </label>
              <p className="text-sm text-muted-foreground">{t("feedbackPrivacy")}</p>
              <Button disabled={hasRequestState} type="submit">
                {status === "saving" ? t("generating") : t("importAnalyze")}
              </Button>
            </form>
            {feedbackAdvice ? (
              <>
                <ReportContent
                  title={t("customerAdvice")}
                  value={feedbackAdvice.actions}
                />
                <div className="grid gap-4 md:grid-cols-2">
                  <MetadataPanel
                    title={t("report.sources")}
                    value={[t("report.feedbackSource", { id: feedbackAdvice.import_id })]}
                  />
                  <MetadataPanel
                    title={t("report.assumptions")}
                    value={[t("report.feedbackHypothesis")]}
                  />
                </div>
              </>
            ) : null}
          </Card>
        ) : null}
        {activeTab === "growth" ? (
          <Card className="space-y-5 p-4 sm:p-6">
            {!growthPlan ? (
              <form className="space-y-4" onSubmit={createGrowthPlan}>
                <p className="text-sm text-muted-foreground">{t("examples.growth")}</p>
                <label className="space-y-1.5 text-sm font-medium">
                  {t("fields.growthMode")}
                  <select
                    className={fieldClassName}
                    onChange={(event) =>
                      setGrowthMode(
                        event.target.value === "grow_business"
                          ? "grow_business"
                          : "start_business"
                      )
                    }
                    disabled={hasRequestState}
                    value={growthMode}
                  >
                    <option value="start_business">{t("growthModes.start_business")}</option>
                    <option value="grow_business">{t("growthModes.grow_business")}</option>
                  </select>
                </label>
                <label className="space-y-1.5 text-sm font-medium">
                  {t("fields.startDate")}
                  <Input
                    onChange={(event) => setGrowthStartDate(event.target.value)}
                    disabled={hasRequestState}
                    required
                    type="date"
                    value={growthStartDate}
                  />
                </label>
                <label className="block space-y-1.5 text-sm font-medium">
                  {t("fields.businessContext")}
                  <textarea
                    className={fieldClassName}
                    maxLength={2000}
                    onChange={(event) => setGrowthContext(event.target.value)}
                    disabled={hasRequestState}
                    required={!hasGrowthSource}
                    rows={3}
                    value={growthContext}
                  />
                </label>
                <p className="text-sm text-muted-foreground">
                  {t("availableSources", { count: history.length })}
                </p>
                <Button disabled={hasRequestState} type="submit">
                  {status === "saving" ? t("generating") : t("generate")}
                </Button>
              </form>
            ) : (
              <GrowthPlanView
                onReviewDateChange={setReviewDate}
                onReviewFocusChange={setReviewFocus}
                onReviewWinsChange={setReviewWins}
                onReviewBlockersChange={setReviewBlockers}
                onReviewMetricChange={setReviewMetric}
                onReviewMetricValueChange={setReviewMetricValue}
                onStatusChange={updateAction}
                onSubmitReview={submitReview}
                reviewWins={reviewWins}
                reviewBlockers={reviewBlockers}
                reviewMetric={reviewMetric}
                reviewMetricValue={reviewMetricValue}
                reviewDate={reviewDate}
                reviewFocus={reviewFocus}
                plan={growthPlan}
                disabled={hasRequestState}
              />
            )}
          </Card>
        ) : null}
        {history.length > 0 ? (
          <Card className="space-y-4 p-4 sm:p-6">
            <label className="block space-y-1.5 text-sm font-medium">
              {t("history.title")}
              <select
                className={fieldClassName}
                onChange={(event) => void selectHistoryReport(event.target.value)}
                disabled={hasRequestState}
                value={selectedReport?.id ?? ""}
              >
                <option value="">{t("history.choose")}</option>
                {history.map((item) => (
                  <option key={item.id} value={item.id}>
                    {t(`reportTypes.${item.type}`, {
                      defaultValue: t("history.report")
                    })} ·{" "}
                    {item.created_at
                      ? new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(
                          new Date(item.created_at)
                        )
                      : item.id}
                  </option>
                ))}
              </select>
            </label>
            {selectedReport ? (
              <div className="space-y-4">
                <ReportContent
                  title=                  {t(`reportTypes.${selectedReport.type}`, {
                    defaultValue: t("history.report")
                  })}
                  value={selectedReport.output}
                />
                <div className="grid gap-4 md:grid-cols-2">
                  <MetadataPanel title={t("report.sources")} value={selectedReport.sources} />
                  <MetadataPanel
                    title={t("report.assumptions")}
                    value={selectedReport.assumptions}
                  />
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    disabled={hasRequestState}
                    onClick={() => void exportReport("pdf")}
                    type="button"
                    variant="outline"
                  >
                    {t("report.exportPdf")}
                  </Button>
                  <Button
                    disabled={hasRequestState}
                    onClick={() => void exportReport("markdown")}
                    type="button"
                    variant="outline"
                  >
                    {t("report.exportMarkdown")}
                  </Button>
                </div>
              </div>
            ) : null}
          </Card>
        ) : null}
      </section>
    </div>
  );
}

function ReportContent({ title, value }: { title: string; value: unknown }) {
  const t = useTranslations("advisorHub.report");
  const values = stringsFromValue(value);
  return (
    <section className="space-y-2" aria-label={title}>
      <h3 className="font-semibold">{title}</h3>
      {values.length ? (
        <ul className="list-inside list-disc space-y-1 text-sm leading-6">
          {values.map((text, index) => (
            <li key={`${index}-${text.slice(0, 20)}`}>{text}</li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted-foreground">{t("noMetadata")}</p>
      )}
    </section>
  );
}

function MetadataPanel({ title, value }: { title: string; value: unknown }) {
  const t = useTranslations("advisorHub.report");
  const values = stringsFromValue(value);
  return (
    <section className="rounded-lg border border-border p-3">
      <h3 className="text-sm font-semibold">{title}</h3>
      {values.length ? (
        <ul className="mt-2 list-inside list-disc space-y-1 text-sm text-muted-foreground">
          {values.map((text, index) => (
            <li key={`${index}-${text.slice(0, 20)}`}>{text}</li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-sm text-muted-foreground">{t("noMetadata")}</p>
      )}
    </section>
  );
}

function GrowthPlanView({
  plan,
  disabled,
  reviewDate,
  reviewFocus,
  reviewWins,
  reviewBlockers,
  reviewMetric,
  reviewMetricValue,
  onStatusChange,
  onReviewDateChange,
  onReviewFocusChange,
  onReviewWinsChange,
  onReviewBlockersChange,
  onReviewMetricChange,
  onReviewMetricValueChange,
  onSubmitReview
}: {
  plan: GrowthPlan;
  disabled: boolean;
  reviewDate: string;
  reviewFocus: string;
  reviewWins: string;
  reviewBlockers: string;
  reviewMetric: string;
  reviewMetricValue: string;
  onStatusChange: (actionId: string, status: string) => void;
  onReviewDateChange: (value: string) => void;
  onReviewFocusChange: (value: string) => void;
  onReviewWinsChange: (value: string) => void;
  onReviewBlockersChange: (value: string) => void;
  onReviewMetricChange: (value: string) => void;
  onReviewMetricValueChange: (value: string) => void;
  onSubmitReview: (event: FormEvent<HTMLFormElement>) => void;
}) {
  const t = useTranslations("advisorHub");
  const growthText = useTranslations("growthPlan");
  const growth = plan.output;
  return (
    <div className="space-y-5">
      <div>
        <h3 className="text-lg font-semibold">{t("growthPlan.title")}</h3>
        <p className="text-sm text-muted-foreground">{growth.summary}</p>
        <p className="mt-2 text-sm text-muted-foreground">
          {growthText("aiPlanIsHypothesis")}
        </p>
        <p className="text-sm text-muted-foreground">
          {growthText("datesCalculatedFromStartDate")}
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          {t("growthPlan.dateRange", {
            start: growth.start_date,
            end: growth.end_date
          })}
        </p>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <MetadataPanel
          title={t("report.sources")}
          value={Object.values(growth.source_report_ids)}
        />
        <MetadataPanel
          title={t("report.assumptions")}
          value={[
            growthText("aiPlanIsHypothesis"),
            growthText("datesCalculatedFromStartDate")
          ]}
        />
      </div>
      <ol className="space-y-3">
        {growth.actions.map((action) => (
          <li className="rounded-lg border border-border p-3" key={action.id}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0 flex-1">
                <p className="font-medium">{action.title}</p>
                <p className="mt-1 text-sm text-muted-foreground">{action.action}</p>
                <p className="mt-2 text-xs text-muted-foreground">
                  {t("growthPlan.actionMeta", {
                    date: action.due_date,
                    role: action.responsible_role,
                    metric: action.metric
                  })}
                </p>
              </div>
              <select
                aria-label={t("growthPlan.statusFor", { title: action.title })}
                className={cn(fieldClassName, "w-auto min-w-36")}
                disabled={disabled}
                onChange={(event) => onStatusChange(action.id, event.target.value)}
                value={action.status}
              >
                {(
                  ["not_started", "in_progress", "blocked", "completed"] as const
                ).map((statusValue) => (
                  <option key={statusValue} value={statusValue}>
                    {t(`growthPlan.statuses.${statusValue}`)}
                  </option>
                ))}
              </select>
            </div>
          </li>
        ))}
      </ol>
      <div className="space-y-2">
        <h4 className="font-semibold">{t("growthPlan.weeklyReviews")}</h4>
        {growth.weekly_reviews.map((review) => (
          <div
            className="rounded-lg border border-border p-3 text-sm"
            key={review.week_start}
          >
            <p className="font-medium">{review.week_start}</p>
            <p className="mt-1">
              <span className="font-medium">{t("growthPlan.focus")}: </span>
              <span className="text-muted-foreground">{review.next_week_focus}</span>
            </p>
            {review.wins.length ? (
              <p className="mt-1">
                <span className="font-medium">{t("growthPlan.wins")}: </span>
                <span className="text-muted-foreground">{review.wins.join("; ")}</span>
              </p>
            ) : null}
            {review.blockers.length ? (
              <p className="mt-1">
                <span className="font-medium">{t("growthPlan.blockers")}: </span>
                <span className="text-muted-foreground">{review.blockers.join("; ")}</span>
              </p>
            ) : null}
            {review.metric_observations.map((observation) => (
              <p className="mt-1 text-muted-foreground" key={observation.metric}>
                {t("growthPlan.metricObservation", {
                  metric: observation.metric,
                  value: observation.observed_value
                })}
              </p>
            ))}
          </div>
        ))}
        <form className="grid gap-3 sm:grid-cols-2" onSubmit={onSubmitReview}>
          <label className="space-y-1 text-sm font-medium">
            {t("fields.reviewWeek")}
            <Input
              disabled={disabled}
              onChange={(event) => onReviewDateChange(event.target.value)}
              required
              type="date"
              value={reviewDate}
            />
          </label>
          <label className="space-y-1 text-sm font-medium">
            {t("fields.reviewWins")}
            <Input
              disabled={disabled}
              maxLength={500}
              onChange={(event) => onReviewWinsChange(event.target.value)}
              value={reviewWins}
            />
          </label>
          <label className="space-y-1 text-sm font-medium">
            {t("fields.reviewBlockers")}
            <Input
              disabled={disabled}
              maxLength={500}
              onChange={(event) => onReviewBlockersChange(event.target.value)}
              value={reviewBlockers}
            />
          </label>
          <label className="space-y-1 text-sm font-medium">
            {t("fields.nextWeekFocus")}
            <Input
              disabled={disabled}
              maxLength={1000}
              onChange={(event) => onReviewFocusChange(event.target.value)}
              required
              value={reviewFocus}
            />
          </label>
          <label className="space-y-1 text-sm font-medium">
            {t("fields.reviewMetric")}
            <Input
              disabled={disabled}
              maxLength={300}
              onChange={(event) => onReviewMetricChange(event.target.value)}
              value={reviewMetric}
            />
          </label>
          <label className="space-y-1 text-sm font-medium">
            {t("fields.reviewMetricValue")}
            <Input
              disabled={disabled}
              maxLength={300}
              onChange={(event) => onReviewMetricValueChange(event.target.value)}
              value={reviewMetricValue}
            />
          </label>
          <Button className="self-end sm:col-span-2" disabled={disabled} type="submit">
            {t("growthPlan.addReview")}
          </Button>
        </form>
      </div>
    </div>
  );
}

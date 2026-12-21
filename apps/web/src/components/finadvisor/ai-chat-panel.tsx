"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useSession } from "next-auth/react";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Icon } from "@/components/ui/icon";
import { Input } from "@/components/ui/input";

import { type PlanCalculations } from "@/components/finadvisor/plan-wizard";

const chatEventSchema = z.object({ text: z.string() });
const chatErrorSchema = z.object({ detail: z.string() });
const chatMetadataSchema = z.object({
  conversation_id: z.string().uuid(),
  intent: z.enum(["tax", "credit", "staffing", "marketing", "bank_choice", "general"]),
  sources: z.array(
    z.object({
      source: z.string(),
      source_url: z.string().url().refine((url) => /^https?:\/\//i.test(url))
    })
  )
});

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
  sources?: z.infer<typeof chatMetadataSchema>["sources"];
};
<<<<<<< HEAD
=======

const planBuilderResultSchema = z.object({
  title: z.string().min(1),
  summary: z.string(),
  schedule: z.array(
    z.object({
      day: z.number().int().min(1).max(30),
      action: z.string().min(1),
      why: z.string(),
      impact: z.string()
    })
  ),
  calculator: z
    .object({
      type: z.string().min(1),
      inputs: z.record(z.unknown())
    })
    .nullable()
    .optional(),
  next_question: z.string()
});

type PlanBuilderResult = z.infer<typeof planBuilderResultSchema>;
>>>>>>> loop/work

export function AIChatPanel({
  calculations,
  mode = "chat",
  onPlanSaved
}: {
  calculations?: PlanCalculations;
  mode?: "chat" | "plan-builder";
  onPlanSaved?: () => void;
}) {
  const t = useTranslations("finadvisor.chat");
  const errors = useTranslations("errors");
  const locale = useLocale();
  const { data: session } = useSession();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string>();
  const [draft, setDraft] = useState("");
  const [requestError, setRequestError] = useState<string>();
  const [isStreaming, setIsStreaming] = useState(false);
  const [copiedMessageIndex, setCopiedMessageIndex] = useState<number>();
<<<<<<< HEAD
=======
  const [planBuilderResult, setPlanBuilderResult] =
    useState<PlanBuilderResult>();
  const [calculatorResult, setCalculatorResult] = useState<unknown>();
  const [completedScheduleDays, setCompletedScheduleDays] = useState<
    number[]
  >([]);
  const [isSavingPlan, setIsSavingPlan] = useState(false);
  const [planSaved, setPlanSaved] = useState(false);
>>>>>>> loop/work
  const transcriptRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!planBuilderResult) return;
    try {
      const stored = window.localStorage.getItem(
        `finadvisor.plan-tracker.${planBuilderResult.title}`
      );
      const parsed = z.array(z.number().int()).safeParse(
        stored ? JSON.parse(stored) : []
      );
      setCompletedScheduleDays(parsed.success ? parsed.data : []);
    } catch {
      setCompletedScheduleDays([]);
    }
  }, [planBuilderResult]);

  useEffect(() => {
    if (!planBuilderResult) return;
    try {
      window.localStorage.setItem(
        `finadvisor.plan-tracker.${planBuilderResult.title}`,
        JSON.stringify(completedScheduleDays)
      );
    } catch {
      return;
    }
  }, [completedScheduleDays, planBuilderResult]);

  useEffect(() => {
    const calculator = planBuilderResult?.calculator;
    const accessToken = session?.accessToken;
    if (!calculator || !accessToken) {
      setCalculatorResult(undefined);
      return;
    }
    let active = true;
    setCalculatorResult(undefined);
    void fetch(`/api/calc/${encodeURIComponent(calculator.type)}`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify(calculator.inputs),
      cache: "no-store"
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error("calculator_failed");
        }
        const result = await response.json();
        if (active) setCalculatorResult(result);
      })
      .catch(() => {
        if (active) setRequestError("calculationFailed");
      });
    return () => {
      active = false;
    };
  }, [planBuilderResult, session?.accessToken]);

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || isStreaming) {
      return;
    }

    setDraft("");
    setRequestError(undefined);
    setIsStreaming(true);
    setMessages((current) => [
      ...current,
      { role: "user", content: question },
      { role: "assistant", content: "" }
    ]);
    try {
      const response = await fetch("/api/chat/stream", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(session?.accessToken
            ? { Authorization: `Bearer ${session.accessToken}` }
            : {})
        },
        body: JSON.stringify({
          locale,
          message: question,
          conversation_id: conversationId ?? null,
<<<<<<< HEAD
          plan_calculations: calculations ?? null
=======
          plan_calculations: calculations ?? null,
          mode: mode === "plan-builder" ? "plan_builder" : "chat"
>>>>>>> loop/work
        })
      });
      if (!response.ok || !response.body) {
        setRequestError(
          response.status === 429
            ? "aiLimitReached"
            : response.status === 503
              ? "chatAIUnavailable"
              : "chatFailed"
        );
        setMessages((current) => current.slice(0, -1));
        return;
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let pendingEvent = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) {
          break;
        }
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split(/\r?\n\r?\n/);
        buffer = frames.pop() ?? "";
        for (const frame of frames) {
          const dataLines = frame
            .split(/\r?\n/)
            .filter((line) => line.startsWith("data:"))
            .map((line) => line.slice(5).trim());
          const eventLine = frame.split(/\r?\n/).find((line) => line.startsWith("event:"));
          if (!dataLines.length) {
            continue;
          }
          const data = dataLines.join("\n");
          const eventName = eventLine?.slice(6).trim();
          if (eventName === "error") {
            const error = chatErrorSchema.safeParse(JSON.parse(data));
            setRequestError(
              error.success && error.data.detail === "chat.ai_unavailable"
                ? "chatAIUnavailable"
                : "chatFailed"
            );
            continue;
          }
          if (eventName === "metadata") {
            const metadata = chatMetadataSchema.safeParse(JSON.parse(data));
            if (!metadata.success) {
              setRequestError("chatFailed");
              continue;
            }
            setConversationId(metadata.data.conversation_id);
            setMessages((current) => {
              const updated = [...current];
              const last = updated.at(-1);
              if (last?.role === "assistant") {
                updated[updated.length - 1] = {
                  ...last,
                  sources: metadata.data.sources
                };
              }
              return updated;
            });
            continue;
          }
          const parsed = chatEventSchema.safeParse(JSON.parse(data));
          if (!parsed.success) {
            setRequestError("chatFailed");
            continue;
          }
          pendingEvent += parsed.data.text;
          const nextText = pendingEvent;
          setMessages((current) => {
            const updated = [...current];
            const last = updated.at(-1);
            if (last?.role === "assistant") {
              updated[updated.length - 1] = {
                ...last,
                content: nextText
              };
            }
            return updated;
          });
          transcriptRef.current?.scrollTo?.({
            top: transcriptRef.current.scrollHeight,
            behavior: "smooth"
          });
        }
      }
      if (mode === "plan-builder") {
        const parsed = planBuilderResultSchema.safeParse(
          JSON.parse(pendingEvent)
        );
        if (parsed.success) {
          setPlanBuilderResult(parsed.data);
          setPlanSaved(false);
          setMessages((current) => {
            const updated = [...current];
            const last = updated.at(-1);
            if (last?.role === "assistant") {
              updated[updated.length - 1] = {
                ...last,
                content: parsed.data.summary
              };
            }
            return updated;
          });
        } else {
          setRequestError("chatFailed");
        }
      }
    } catch {
      setRequestError("chatFailed");
      setMessages((current) => {
        const updated = [...current];
        if (updated.at(-1)?.role === "assistant") {
          updated.pop();
        }
        return updated;
      });
    } finally {
      setIsStreaming(false);
    }
  }

  function setQuickPrompt(prompt: string) {
    setDraft(prompt);
  }

  async function copyResponse(content: string, index: number) {
    setRequestError(undefined);
    try {
      await navigator.clipboard.writeText(content);
      setCopiedMessageIndex(index);
    } catch {
      setRequestError("chatCopyFailed");
    }
  }

<<<<<<< HEAD
=======
  async function savePlan() {
    if (!planBuilderResult || !session?.accessToken) {
      setRequestError("planSessionRequired");
      return;
    }
    setIsSavingPlan(true);
    setRequestError(undefined);
    try {
      const response = await fetch("/api/plans", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${session.accessToken}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          business_name: planBuilderResult.title,
          location: "AI plan",
          sector_id: "generic_other",
          inputs: {
            ai_draft: true,
            content: JSON.stringify(planBuilderResult),
            schedule: planBuilderResult.schedule
          }
        })
      });
      if (!response.ok) {
        setRequestError("planEditFailed");
        return;
      }
      setPlanSaved(true);
      onPlanSaved?.();
    } catch {
      setRequestError("planServiceUnavailable");
    } finally {
      setIsSavingPlan(false);
    }
  }

  function toggleScheduleDay(day: number) {
    setCompletedScheduleDays((current) =>
      current.includes(day)
        ? current.filter((item) => item !== day)
        : [...current, day]
    );
  }

>>>>>>> loop/work
  return (
    <Card
      className={`relative isolate flex flex-col p-0 ${
        mode === "plan-builder"
          ? "min-h-0 overflow-visible border-0 bg-transparent shadow-none"
          : "min-h-[calc(100vh-9rem)] overflow-hidden border-border/70 bg-card/95 shadow-2xl shadow-primary/5"
      }`}
    >
      {mode !== "plan-builder" ? (
        <div
          aria-hidden="true"
          className="absolute -right-24 -top-24 -z-10 size-72 rounded-full bg-primary/10 blur-3xl"
        />
      ) : null}
      <div
        className={`${
          mode === "plan-builder"
            ? "px-4 pb-5 pt-4 text-center sm:px-7 sm:pb-7 sm:pt-6"
            : "border-b border-border/70 px-5 py-5 sm:px-7 sm:py-6"
        }`}
      >
        <div
          className={`flex items-start gap-4 ${
            mode === "plan-builder" ? "justify-center text-center" : ""
          }`}
        >
          {mode !== "plan-builder" ? (
            <span className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-primary/10 text-primary">
              <Icon className="size-5" name="sparkles" />
            </span>
          ) : null}
          <div className={mode === "plan-builder" ? "max-w-3xl" : ""}>
            <p
              className={
                mode === "plan-builder"
                  ? "mx-auto inline-flex items-center gap-2 rounded-full border border-primary/25 bg-primary/10 px-3 py-1.5 text-[0.7rem] font-semibold uppercase tracking-[0.14em] text-primary"
                  : "text-xs font-semibold uppercase tracking-[0.18em] text-primary"
              }
            >
              {mode === "plan-builder" ? (
                <Icon className="size-3.5" name="sparkles" />
              ) : null}
              {mode === "plan-builder"
                ? t("planBuilder.eyebrow")
                : t("eyebrow")}
            </p>
            {mode === "plan-builder" ? (
              <h1 className="mt-4 text-3xl font-semibold leading-tight tracking-tight sm:text-4xl">
                {t("planBuilder.title")}
              </h1>
            ) : (
              <h2 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">
                {t("title")}
              </h2>
            )}
            <p
              className={`mt-3 text-sm leading-6 text-muted-foreground ${
                mode === "plan-builder" ? "mx-auto max-w-2xl" : "max-w-2xl"
              }`}
            >
              {mode === "plan-builder"
                ? t("planBuilder.description")
                : calculations
                  ? t("planAttached")
                  : t("noPlanAttached")}
            </p>
          </div>
        </div>
        {mode === "plan-builder" && planBuilderResult ? (
          <section className="border-t border-border/70 px-5 py-5 sm:px-7">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-primary">
                  {t("planBuilder.resultLabel")}
                </p>
                <h3 className="mt-2 text-xl font-semibold">
                  {planBuilderResult.title}
                </h3>
              </div>
              <Button
                disabled={isSavingPlan || planSaved}
                loading={isSavingPlan}
                onClick={() => void savePlan()}
                type="button"
                variant="outline"
              >
                {planSaved
                  ? t("planBuilder.saved")
                  : t("planBuilder.savePlan")}
              </Button>
            </div>
            {planBuilderResult.schedule.length ? (
              <div className="mt-5 space-y-3">
                {planBuilderResult.schedule.map((item) => {
                  const complete = completedScheduleDays.includes(item.day);
                  return (
                    <article
                      className={`rounded-2xl border p-4 transition-colors ${
                        complete
                          ? "border-primary/30 bg-primary/10"
                          : "border-border bg-background"
                      }`}
                      key={item.day}
                    >
                      <div className="flex items-start gap-3">
                        <button
                          aria-label={t("planBuilder.toggleDay", {
                            day: item.day
                          })}
                          aria-pressed={complete}
                          className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-full border border-primary/30 text-xs font-semibold text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                          onClick={() => toggleScheduleDay(item.day)}
                          type="button"
                        >
                          {complete ? "✓" : item.day}
                        </button>
                        <div>
                          <p className="font-semibold">{item.action}</p>
                          <p className="mt-1 text-sm text-muted-foreground">
                            {item.why}
                          </p>
                          <p className="mt-2 text-sm text-primary">
                            {item.impact}
                          </p>
                        </div>
                      </div>
                    </article>
                  );
                })}
              </div>
            ) : null}
            {planBuilderResult.next_question ? (
              <p className="mt-4 rounded-xl bg-muted p-4 text-sm leading-6">
                {planBuilderResult.next_question}
              </p>
            ) : null}
            {calculatorResult ? (
              <div className="mt-4 rounded-2xl border border-primary/20 bg-primary/5 p-4">
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-primary">
                  {t("planBuilder.calculatorResult")}
                </p>
                <pre className="mt-3 max-h-72 overflow-auto whitespace-pre-wrap break-words text-xs leading-5 text-muted-foreground">
                  {JSON.stringify(calculatorResult, null, 2)}
                </pre>
              </div>
            ) : null}
          </section>
        ) : null}
      </div>
      <form
        className={`mx-auto w-full pt-4 ${
          mode === "plan-builder"
            ? "max-w-3xl px-4 sm:px-7"
            : "max-w-4xl px-5 sm:px-7"
        }`}
        onSubmit={sendMessage}
      >
        <div
          className={`rounded-3xl border p-3 transition-colors focus-within:border-primary/60 ${
            mode === "plan-builder"
              ? "border-primary/40 bg-card/85 shadow-2xl shadow-primary/10"
              : "border-border bg-background shadow-lg shadow-primary/5"
          }`}
        >
          <div className="flex items-center gap-3">
            <label className="sr-only" htmlFor="finadvisor-chat-input">
              {t("messageLabel")}
            </label>
            <Input
              autoComplete="off"
              className="h-12 border-0 bg-transparent px-2 text-base shadow-none focus-visible:ring-0"
              id="finadvisor-chat-input"
              maxLength={4000}
              placeholder={
                mode === "plan-builder"
                  ? t("planBuilder.placeholder")
                  : t("placeholder")
              }
              required
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
            />
            <Button
              aria-label={isStreaming ? t("sending") : t("send")}
              disabled={isStreaming || !draft.trim()}
              size="icon"
              type="submit"
            >
              <Icon className="size-4" name="arrowRight" />
            </Button>
          </div>
          <div className="mt-2 flex items-center gap-1 border-t border-border/70 pt-2">
            <span className="ml-1 flex size-8 items-center justify-center rounded-lg text-muted-foreground">
              <Icon className="size-4" name="plus" />
            </span>
            <span className="flex size-8 items-center justify-center rounded-lg text-muted-foreground">
              <Icon className="size-4" name="sparkles" />
            </span>
            <span className="flex size-8 items-center justify-center rounded-lg text-muted-foreground">
              <Icon className="size-4" name="shuffle" />
            </span>
          </div>
        </div>
      </form>
      <div
        className={`mx-auto flex w-full flex-wrap justify-center gap-2 py-4 ${
          mode === "plan-builder"
            ? "max-w-3xl px-4 sm:px-7"
            : "max-w-4xl px-5 sm:px-7"
        }`}
      >
        {(mode === "plan-builder"
          ? (["businessIdea", "earnMoney", "firstSteps"] as const)
          : (["breakEven", "loan", "missingInfo"] as const)
        ).map((promptKey) => (
          <Button
            className="h-9 rounded-full border-border/70 bg-background px-4 text-xs"
            key={promptKey}
            onClick={() =>
              setQuickPrompt(
                mode === "plan-builder"
                  ? t(`planBuilder.quickPrompts.${promptKey}`)
                  : t(`quickPrompts.${promptKey}`)
              )
            }
            type="button"
            variant="outline"
          >
            {mode === "plan-builder"
              ? t(`planBuilder.quickPrompts.${promptKey}`)
              : t(`quickPrompts.${promptKey}`)}
          </Button>
        ))}
      </div>
      <div
        aria-label={t("transcript")}
        className={`space-y-5 overflow-y-auto ${
          mode === "plan-builder"
            ? "mx-auto w-full max-w-3xl px-4 py-4 sm:px-7"
            : "flex-1 px-5 py-6 sm:px-7"
        } ${!messages.length && mode === "plan-builder" ? "hidden" : ""}`}
        ref={transcriptRef}
        role="log"
      >
        {!messages.length && mode !== "plan-builder" ? (
          <div className="mx-auto flex min-h-64 max-w-xl flex-col items-center justify-center text-center">
            <span className="flex size-14 items-center justify-center rounded-2xl border border-primary/20 bg-primary/10 text-primary">
              <Icon className="size-6" name="sparkles" />
            </span>
            <p className="mt-4 text-base font-semibold">
              {t("empty")}
            </p>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              {t("empty")}
            </p>
          </div>
        ) : null}
        {messages.map((message, index) => (
          <div
            className={`mx-auto w-full max-w-3xl rounded-3xl px-5 py-4 text-sm leading-6 shadow-sm ${
              message.role === "user"
                ? "ml-auto bg-primary text-primary-foreground"
                : "border border-border bg-background text-card-foreground"
            }`}
            key={`${message.role}-${index}`}
          >
            {message.content || (isStreaming && index === messages.length - 1 ? t("thinking") : "")}
            {message.role === "assistant" && message.sources?.length ? (
              <div className="mt-3 border-t border-border pt-3">
                <p className="font-semibold">{t("sourcesTitle")}</p>
                <ul className="mt-1 space-y-1">
                  {message.sources.map((source) => (
                    <li key={`${source.source}-${source.source_url}`}>
                      <a
                        className="underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        href={source.source_url}
                        rel="noopener noreferrer"
                        target="_blank"
                      >
                        {source.source}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            {message.role === "assistant" && message.content ? (
              <Button
                className="mt-3"
                disabled={isStreaming}
                onClick={() => void copyResponse(message.content, index)}
                type="button"
                variant="outline"
              >
                {copiedMessageIndex === index
                  ? t("responseCopied")
                  : t("copyResponse")}
              </Button>
            ) : null}
          </div>
        ))}
      </div>
      {requestError ? (
        <p className="mt-3 text-sm text-red-600" role="alert">
          {errors(requestError)}
        </p>
      ) : null}
    </Card>
  );
}

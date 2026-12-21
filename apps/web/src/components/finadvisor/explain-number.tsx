"use client";

import { useState, type ReactNode } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useSession } from "next-auth/react";
import { z } from "zod";

import { Button } from "@/components/ui/button";

const rephraseSchema = z.object({ text: z.string().min(1) });

export type CalculationExplanation = {
  formula: string;
  inputs: Record<string, string>;
};

export type GlossaryTermKey =
  | "overall"
  | "runway"
  | "grossMargin"
  | "breakEvenBuffer"
  | "dscr"
  | "payrollRatio"
  | "rentRatio"
  | "startupCost"
  | "payroll"
  | "employerCost"
  | "tax"
  | "taxableBase"
  | "profit"
  | "debtService"
  | "cash"
  | "interest"
  | "breakEvenRevenue"
  | "breakEvenUnits"
  | "targetRevenue"
  | "minimumPrice"
  | "revenue";

export function GlossaryTerm({
  term,
  children
}: {
  term: GlossaryTermKey;
  children: ReactNode;
}) {
  const t = useTranslations("finadvisor.glossary");
  const definition = t(term);

  return (
    <span className="inline-flex items-center gap-1">
      {children}
      <abbr
        aria-label={definition}
        className="cursor-help text-primary no-underline hover:text-primary/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        tabIndex={0}
        title={definition}
      >
        i
      </abbr>
    </span>
  );
}

export function ExplainNumber({
  label,
  value,
  explanation
}: {
  label: string;
  value: string;
  explanation: CalculationExplanation;
}) {
  const t = useTranslations("finadvisor.explain");
  const locale = useLocale();
  const { data: session } = useSession();
  const [isRephrasing, setIsRephrasing] = useState(false);
  const [aiText, setAiText] = useState<string>();
  const [error, setError] = useState(false);

  async function rephrase() {
    if (!session?.accessToken) return;
    setIsRephrasing(true);
    setError(false);
    setAiText(undefined);
    try {
      const response = await fetch("/api/calc/explain", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${session.accessToken}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          locale,
          formula: explanation.formula,
          inputs: explanation.inputs
        })
      });
      if (!response.ok) {
        setError(true);
        return;
      }
      const parsed = rephraseSchema.safeParse(await response.json());
      if (!parsed.success) {
        setError(true);
        return;
      }
      setAiText(parsed.data.text);
    } catch (caught) {
      if (!(caught instanceof TypeError || caught instanceof SyntaxError)) {
        throw caught;
      }
      setError(true);
    } finally {
      setIsRephrasing(false);
    }
  }

  return (
    <details className="mt-3 rounded-lg border border-border p-3 text-sm">
      <summary className="cursor-pointer font-medium text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
        {t("summary", { label })}
      </summary>
      <div className="mt-3 space-y-3">
        <p>
          <span className="font-medium">{t("value")}: </span>
          <span className="tabular-nums">{value}</span>
        </p>
        <p className="break-words">
          <span className="font-medium">{t("formula")}: </span>
          <code>{explanation.formula}</code>
        </p>
        <div>
          <p className="font-medium">{t("inputs")}</p>
          <ul className="mt-1 list-inside list-disc text-muted-foreground">
            {Object.entries(explanation.inputs).map(([name, input]) => (
              <li className="break-words" key={name}>
                {t("input", {
                  name: t.has(`inputNames.${name}`)
                    ? t(`inputNames.${name}`)
                    : name.replaceAll("_", " "),
                  value: input
                })}
              </li>
            ))}
          </ul>
        </div>
        {session?.accessToken ? (
          <Button
            disabled={isRephrasing}
            loading={isRephrasing}
            onClick={() => void rephrase()}
            type="button"
            variant="outline"
          >
            {isRephrasing ? t("rephrasing") : t("rephrase")}
          </Button>
        ) : null}
        {error ? (
          <p className="text-sm text-destructive" role="alert">
            {t("rephraseFailed")}
          </p>
        ) : null}
        {aiText ? (
          <p aria-live="polite" className="rounded-md bg-muted p-3">
            <span className="font-medium">{t("aiRephrase")}: </span>
            {aiText}
          </p>
        ) : null}
      </div>
    </details>
  );
}

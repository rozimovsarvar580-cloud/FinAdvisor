"use client";

import { Fragment } from "react";
import type { ReactNode } from "react";
import { useTranslations } from "next-intl";
import { z } from "zod";

const chartPointSchema = z.object({
  label: z.string(),
  x: z.number().finite().min(0).max(100),
  y: z.number().finite().min(0).max(100)
});

const chartSchema = z.object({
  title: z.string(),
  points: z.array(chartPointSchema).min(1)
});

type Scalar = string | number | boolean | null;
type ScalarRecord = Record<string, Scalar>;

function isScalar(value: unknown): value is Scalar {
  return (
    value === null ||
    typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean"
  );
}

function isScalarRecord(value: unknown): value is ScalarRecord {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value) &&
    Object.values(value).every(isScalar)
  );
}

function displayValue(
  value: Scalar,
  labels: { empty: string; yes: string; no: string }
): string {
  if (value === null) return labels.empty;
  if (typeof value === "boolean") return value ? labels.yes : labels.no;
  return String(value);
}

function renderValue(
  label: string,
  value: unknown,
  labels: { empty: string; yes: string; no: string },
  depth = 0
): ReactNode {
  if (isScalar(value)) {
    return (
      <div className="grid gap-1 border-b border-border/60 py-2 sm:grid-cols-[minmax(8rem,0.8fr)_2fr]">
        <dt className="break-words font-medium text-muted-foreground">{label}</dt>
        <dd className="break-words text-foreground">
          {displayValue(value, labels)}
        </dd>
      </div>
    );
  }

  if (Array.isArray(value) && value.length && value.every(isScalarRecord)) {
    const records = value.slice(0, 100);
    const columns = [...new Set(records.flatMap((record) => Object.keys(record)))];
    return (
      <div className="max-w-full overflow-x-auto py-2">
        <table className="w-full border-collapse text-left text-xs">
          <caption className="pb-2 text-left font-semibold text-foreground">
            {label}
          </caption>
          <thead>
            <tr>
              {columns.map((column) => (
                <th
                  className="border-b border-border px-3 py-2 font-semibold text-muted-foreground"
                  key={column}
                  scope="col"
                >
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {records.map((record, rowIndex) => (
              <tr key={`${label}-${rowIndex}`}>
                {columns.map((column) => (
                  <td
                    className="border-b border-border/60 px-3 py-2 align-top text-foreground"
                    key={column}
                  >
                    {displayValue(record[column] ?? null, labels)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  if (Array.isArray(value)) {
    return (
      <div className="border-b border-border/60 py-2">
        <dt className="mb-1 font-medium text-muted-foreground">{label}</dt>
        <dd className="space-y-2 pl-3">
          {value.slice(0, 25).map((item, index) => (
            <div key={`${label}-${index}`}>
              {renderValue(
                `${label} ${index + 1}`,
                item,
                labels,
                depth + 1
              )}
            </div>
          ))}
        </dd>
      </div>
    );
  }

  if (typeof value === "object" && value !== null && depth < 3) {
    return (
      <div className="border-b border-border/60 py-2">
        <dt className="mb-1 font-medium text-muted-foreground">{label}</dt>
        <dd className="pl-3">
          <dl>
            {Object.entries(value)
              .slice(0, 25)
              .map(([key, child]) => (
                <Fragment key={key}>
                  {renderValue(key, child, labels, depth + 1)}
                </Fragment>
              ))}
          </dl>
        </dd>
      </div>
    );
  }

  return (
    <div className="border-b border-border/60 py-2">
      <dt className="mb-1 font-medium text-muted-foreground">{label}</dt>
      <dd className="overflow-x-auto whitespace-pre-wrap break-words text-foreground">
        {JSON.stringify(value)}
      </dd>
    </div>
  );
}

export function ToolResult({
  toolName,
  result
}: {
  toolName: string;
  result: Record<string, unknown>;
}) {
  const t = useTranslations("finadvisor.chat");
  const valueLabels = {
    empty: t("toolResultEmpty"),
    yes: t("toolResultYes"),
    no: t("toolResultNo")
  };
  const ok = result.ok !== false;
  const fileContent =
    result.content_type === "text/csv" && typeof result.content === "string"
      ? result.content
      : undefined;
  const filename =
    typeof result.filename === "string"
      ? result.filename.replace(/[^a-zA-Z0-9._-]/g, "_")
      : "finadvisor-export.csv";
  const downloadName = filename || "finadvisor-export.csv";
  const chartCandidate = z.array(chartSchema).safeParse(result.charts);
  const visibleEntries = Object.entries(result).filter(
    ([key]) =>
      !["ok", "error_code", "content", "content_type", "filename", "charts"].includes(
        key
      )
  );

  return (
    <section
      aria-label={t("toolResultLabel")}
      className="mt-3 rounded-2xl border border-border/70 bg-muted/30 p-4"
      data-tool-name={toolName}
    >
      {!ok ? (
        <p className="text-sm text-destructive">{t("toolOperationFailed")}</p>
      ) : null}
      {fileContent !== undefined ? (
        <a
          className="inline-flex min-h-10 items-center rounded-xl border border-primary/30 px-4 py-2 text-sm font-medium text-primary transition-colors hover:bg-primary/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          download={downloadName}
          href={`data:text/csv;charset=utf-8,${encodeURIComponent(fileContent)}`}
        >
          {t("downloadToolResult")}
        </a>
      ) : null}
      {chartCandidate.success
        ? chartCandidate.data.map((chart) => (
            <figure className="mt-3" key={chart.title}>
              <figcaption className="mb-2 text-sm font-semibold">
                {chart.title}
              </figcaption>
              <svg
                aria-label={chart.title}
                className="h-40 w-full overflow-visible rounded-xl border border-border/60 bg-background p-2"
                role="img"
                viewBox="0 0 100 100"
              >
                <polyline
                  fill="none"
                  points={chart.points
                    .map((point) => `${point.x},${100 - point.y}`)
                    .join(" ")}
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="2"
                  className="text-primary"
                />
              </svg>
              <ol className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
                {chart.points.map((point) => (
                  <li key={`${chart.title}-${point.label}`}>{point.label}</li>
                ))}
              </ol>
            </figure>
          ))
        : null}
      {visibleEntries.length ? (
        <dl className="mt-2">
          {visibleEntries.map(([key, value]) => (
            <Fragment key={key}>{renderValue(key, value, valueLabels)}</Fragment>
          ))}
        </dl>
      ) : null}
    </section>
  );
}

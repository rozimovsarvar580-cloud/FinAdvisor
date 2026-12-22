import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { describe, expect, it } from "vitest";

import enMessages from "@/messages/en.json";

import { ToolResult } from "./tool-result";

function renderToolResult(result: Record<string, unknown>) {
  return render(
    <NextIntlClientProvider
      locale="en"
      messages={enMessages as unknown as AbstractIntlMessages}
    >
      <ToolResult result={result} toolName="cashflow_forecast" />
    </NextIntlClientProvider>
  );
}

describe("ToolResult", () => {
  it("renders structured tool data as a table and accessible chart", () => {
    renderToolResult({
      ok: true,
      forecast: {
        weeks: [
          { week: 1, closing_cash: "1200.00" },
          { week: 2, closing_cash: "900.00" }
        ]
      },
      charts: [
        {
          title: "Expected cash flow",
          points: [
            { label: "Week 1", x: 0, y: 80 },
            { label: "Week 2", x: 100, y: 35 }
          ]
        }
      ]
    });

    expect(screen.getByRole("table", { name: "weeks" })).toBeDefined();
    expect(screen.getByText("1200.00")).toBeDefined();
    expect(screen.getByRole("img", { name: "Expected cash flow" })).toBeDefined();
  });

  it("offers a sanitized CSV download and reports tool errors clearly", () => {
    const { rerender } = renderToolResult({
      ok: true,
      content_type: "text/csv",
      filename: "../../cash-flow.csv",
      content: "metric,value\nrevenue,100"
    });

    const download = screen.getByRole("link", { name: "Download CSV" });
    expect(download.getAttribute("download")).toBe(".._.._cash-flow.csv");
    expect(download.getAttribute("href")).toContain("metric%2Cvalue");

    rerender(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <ToolResult
          result={{ ok: false, error_code: "ai_tools.invalid_arguments" }}
          toolName="finance_calculate"
        />
      </NextIntlClientProvider>
    );
    expect(
      screen.getByText("The requested operation could not be completed.")
    ).toBeDefined();
  });
});

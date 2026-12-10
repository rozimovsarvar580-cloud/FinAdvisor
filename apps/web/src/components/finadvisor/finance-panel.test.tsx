import { render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

vi.mock("next-auth/react", () => ({
  useSession: () => ({ data: { accessToken: "test-token" } })
}));
vi.mock("next/dynamic", () => ({ default: () => () => null }));

import { FinancePanel } from "./finance-panel";

describe("FinancePanel", () => {
  beforeEach(() => {
    const weeks = ["120", "100", "80"].map((closing_cash, index) => ({
      week: index + 1,
      opening_cash: "100",
      revenue: "50",
      expenses: "40",
      net_cash_flow: "10",
      closing_cash
    }));
    vi.stubGlobal("fetch", vi.fn(async () => ({
      ok: true,
      json: async () => ({
        source: "plan",
        forecast: {
          best: { name: "Best", closing_cash: "120", weeks },
          expected: { name: "Expected", closing_cash: "100", weeks },
          worst: { name: "Worst", closing_cash: "80", weeks }
        },
        budget_vs_actual: {
          planned_revenue: "100",
          actual_revenue: "90",
          revenue_variance: "-10",
          revenue_variance_percent: "-10",
          planned_expenses: "60",
          actual_expenses: "65",
          expense_variance: "5",
          expense_variance_percent: "8",
          planned_profit: "40",
          actual_profit: "25",
          profit_variance: "-15"
        }
      })
    })));
  });

  it("shows the finance sections and loaded forecast", async () => {
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <FinancePanel />
      </NextIntlClientProvider>
    );

    expect(screen.getByText("Finance dashboard")).toBeDefined();
    expect(screen.getByLabelText("Cash balance (UZS)")).toHaveProperty("value", "");
    expect(screen.getByLabelText("Selling price (UZS)")).toHaveProperty("value", "");
    await waitFor(() => {
      expect(screen.getByText("13-week cash-flow forecast")).toBeDefined();
      expect(screen.getByText("Revenue")).toBeDefined();
      expect(
        screen
          .getByRole("img", { name: "Expected" })
          .querySelector("polyline")
          ?.getAttribute("points")
      ).toBe("2.0,4.0 65.0,20.0 128.0,36.0");
    });
  });

  it("announces forecast connection failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <FinancePanel />
      </NextIntlClientProvider>
    );

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(
      "Could not connect to the calculator service. Try again later"
    );
  });
});

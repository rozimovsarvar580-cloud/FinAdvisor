import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

const sessionState = {
  status: "authenticated",
  data: { accessToken: "dashboard-token" }
};

vi.mock("next-auth/react", () => ({
  useSession: () => sessionState
}));

vi.mock("@/i18n/navigation", () => ({
  Link: ({
    children,
    href,
    ...props
  }: React.AnchorHTMLAttributes<HTMLAnchorElement>) => (
    <a href={href} {...props}>
      {children}
    </a>
  )
}));

import { BusinessDashboard } from "./business-dashboard";

afterEach(() => {
  vi.unstubAllGlobals();
});

beforeEach(() => {
  sessionState.status = "authenticated";
});

function business(id: string, name: string, revenue: string | null) {
  const months = Array.from({ length: 12 }, (_, index) => {
    const month = `2026-${String(index + 1).padStart(2, "0")}`;
    return {
      month,
      revenue: revenue ?? "1000.00",
      expenses: "600.00",
      profit: "400.00"
    };
  });
  return {
    business_id: id,
    business_name: name,
    sector_id: "retail_shop",
    currency: "UZS",
    actuals: {
      start_month: "2025-11",
      end_date: "2026-10-31",
      revenue,
      expenses: revenue === null ? null : "1800.00",
      profit: revenue === null ? null : "700.00",
      months: revenue === null ? [] : months.slice(9, 11)
    },
    forecast: {
      months: revenue === null ? null : months,
      source: revenue === null ? null : "saved_plan",
      revenue_growth_percent: revenue === null ? null : "12.5"
    },
    charts: {
      forecast:
        revenue === null
          ? null
          : months.map((month, index) => ({
              month: month.month,
              x: Math.round((index * 100) / 11),
              y: 50,
              revenue: month.revenue
            })),
      actuals:
        revenue === null
          ? []
          : [
              {
                month: "2026-10",
                revenue_height: 100,
                expenses_height: 60
              },
              {
                month: "2026-11",
                revenue_height: 80,
                expenses_height: 40
              }
            ],
      startup_budget: {
        capex_share_percent: revenue === null ? null : 70,
        other_share_percent: revenue === null ? null : 30
      }
    },
    startup_budget: {
      total: revenue === null ? null : "20000.00",
      equipment_and_capex: revenue === null ? null : "14000.00",
      other: revenue === null ? null : "6000.00"
    },
    break_even_revenue: revenue === null ? null : "800.00",
    loans: {
      principal: null,
      monthly_payment: null,
      annual_debt_service: null
    },
    health: {
      score: revenue === null ? null : "82.5",
      status: revenue === null ? "insufficient_data" : "watch",
      market_size: { value: null, source: null, verified: false },
      risk: "not_assessed",
      profitability: revenue === null ? null : "700.00",
      benchmark_verified: revenue === null ? null : false,
      benchmark_source: revenue === null ? null : "TODO(VERIFY)",
      ring_dash_offset_percent: revenue === null ? null : 17,
      missing_fields: revenue === null ? ["cash_balance"] : []
    },
    missing_fields:
      revenue === null
        ? [
            "actual_income",
            "actual_expenses",
            "revenue_forecast",
            "startup_budget_split",
            "health_score"
          ]
        : ["market_size"],
    formulas: {}
  };
}

function renderDashboard() {
  return render(
    <NextIntlClientProvider
      locale="en"
      messages={enMessages as unknown as AbstractIntlMessages}
    >
      <BusinessDashboard />
    </NextIntlClientProvider>
  );
}

function overviewResponse(items: ReturnType<typeof business>[]) {
  return {
    count: items.length,
    items,
    comparison: items.map((item, index) => ({
      business_id: item.business_id,
      business_name: item.business_name,
      actual_revenue: item.actuals.revenue,
      width_percent: item.actuals.revenue === null ? 0 : index === 0 ? 100 : 70
    }))
  };
}

describe("business dashboard", () => {
  it("shows all businesses, comparison, and accessible detail charts", async () => {
    const items = [
      business("bakery", "Neighborhood bakery", "2500.00"),
      business("cafe", "Corner cafe", "1800.00")
    ];
    const fetchMock = vi
      .fn()
      .mockResolvedValue(Response.json(overviewResponse(items)));
    vi.stubGlobal("fetch", fetchMock);

    renderDashboard();

    expect(await screen.findAllByText("Neighborhood bakery")).toHaveLength(3);
    expect(screen.getAllByText("Corner cafe").length).toBeGreaterThan(0);
    expect(
      screen.getByRole("img", { name: "Recorded revenue comparison" })
    ).toBeDefined();
    expect(
      screen.getAllByRole("heading", { name: "Neighborhood bakery" }).length
    ).toBe(2);
    expect(
      screen.getByRole("img", { name: /12-month revenue forecast/ })
    ).toBeDefined();
    expect(
      screen.getByRole("img", {
        name: "Share of the total startup budget assigned to equipment and other costs."
      })
    ).toBeDefined();
    expect(
      screen.getByRole("img", { name: /Health score ring/ })
    ).toBeDefined();
    expect(screen.getByText("Risk indicator: Needs review")).toBeDefined();
    expect(
      screen.getByText(
        "This score uses unverified benchmark thresholds and is an estimate, not a verified assessment."
      )
    ).toBeDefined();
    expect(
      screen.getByRole("img", { name: "Recorded income and expenses" })
    ).toBeDefined();
    expect(
      screen.getByRole("link", { name: "Ask FinAdvisor to help" }).getAttribute("href")
    ).toContain("/app/finadvisor?prompt=");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/businesses/dashboard",
      expect.objectContaining({
        headers: { Authorization: "Bearer dashboard-token" },
        cache: "no-store"
      })
    );

    fireEvent.click(screen.getByRole("button", { name: /Corner cafe/ }));
    await waitFor(() => {
      expect(
        screen.getAllByRole("heading", { name: "Corner cafe" }).length
      ).toBeGreaterThan(0);
    });
  });

  it("shows missing-data states and links directly to an AI prompt", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json(overviewResponse([business("new", "New bakery", null)]))
      )
    );

    renderDashboard();

    expect(
      (await screen.findAllByText("This chart needs additional business data."))
        .length
    ).toBe(3);
    expect(screen.getByText("Complete your business data")).toBeDefined();
    const askAI = screen.getAllByRole("link", {
      name: "Ask FinAdvisor to help"
    })[0];
    expect(askAI.getAttribute("href")).toContain("prompt=");
  });

  it("surfaces API errors and can retry", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        Response.json({ detail: "unavailable" }, { status: 503 })
      )
      .mockResolvedValueOnce(Response.json(overviewResponse([])));
    vi.stubGlobal("fetch", fetchMock);

    renderDashboard();

    expect((await screen.findByRole("alert")).textContent).toBe(
      "Could not load your business dashboards."
    );
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Add your first business")).toBeDefined();
  });
});

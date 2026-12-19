import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

const { sessionState } = vi.hoisted(() => ({
  sessionState: {
    status: "authenticated",
    data: { accessToken: "owner-token", user: { id: "owner" } }
  }
}));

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

import { OwnerDashboard } from "./owner-dashboard";

function renderDashboard() {
  return render(
    <NextIntlClientProvider
      locale="en"
      messages={enMessages as unknown as AbstractIntlMessages}
    >
      <OwnerDashboard />
    </NextIntlClientProvider>
  );
}

function report(
  id: string,
  createdAt: string,
  health: {
    overall_score: string;
    liquidity_runway_months: string;
    gross_margin_percent: string;
    benchmark_verified: boolean;
  },
  recommendations: Array<{
    title: string;
    why: string;
    priority: "urgent" | "high" | "medium" | "low";
    expected_impact: string;
    effort: string;
    concrete_steps: string[];
    metric_to_track: string;
  }> = []
) {
  return {
    id,
    created_at: createdAt,
    input: { health_check: health },
    output: { recommendations }
  };
}

describe("owner dashboard", () => {
  beforeEach(() => {
    sessionState.status = "authenticated";
    vi.stubGlobal("fetch", vi.fn());
  });

  it("shows the latest health, margin history, and one prioritized action", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(
        JSON.stringify({
          items: [
            report(
              "latest",
              "2026-03-02T00:00:00Z",
              {
                overall_score: "82",
                liquidity_runway_months: "4",
                gross_margin_percent: "35",
                benchmark_verified: false
              },
              [
                {
                  title: "Top action",
                  why: "Address the highest-priority finding.",
                  priority: "urgent",
                  expected_impact: "Improves operating resilience.",
                  effort: "medium",
                  concrete_steps: ["Review weekly records"],
                  metric_to_track: "Cash runway"
                },
                {
                  title: "Follow-up action",
                  why: "Review the next finding.",
                  priority: "high",
                  expected_impact: "Supports a review.",
                  effort: "low",
                  concrete_steps: [],
                  metric_to_track: "Gross margin"
                }
              ]
            ),
            report("older", "2026-02-01T00:00:00Z", {
              overall_score: "70",
              liquidity_runway_months: "3",
              gross_margin_percent: "30",
              benchmark_verified: false
            })
          ]
        }),
        { status: 200 }
      )
    );

    renderDashboard();

    expect(await screen.findByText("82")).toBeDefined();
    expect(
      screen.getByRole("heading", { name: "Business health" }).parentElement
        ?.parentElement?.parentElement?.className
    ).toContain("max-[240px]:p-3");
    expect(
      screen.getByRole("group", { name: "Cash runway" }).textContent
    ).toMatch(/4\s*months/);
    expect(screen.getByRole("heading", { name: "Top action" })).toBeDefined();
    expect(screen.getByRole("heading", { name: "Follow-up action" })).toBeDefined();
    expect(screen.getByText(/benchmarks are not verified/i)).toBeDefined();
    const marginTrend = screen.getByRole("list", { name: "Gross margin trend" });
    const trendText = marginTrend.textContent ?? "";
    expect(trendText.indexOf("30%")).toBeLessThan(trendText.indexOf("35%"));
    expect(
      fetch
    ).toHaveBeenCalledWith(
      "/api/advisor/reports?type=financial_management&limit=50",
      expect.objectContaining({
        headers: { Authorization: "Bearer owner-token" },
        cache: "no-store"
      })
    );
  });

  it("shows a first-use empty state with a link to the financial workspace", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response(JSON.stringify({ items: [] }), { status: 200 })
    );

    renderDashboard();

    expect(
      await screen.findByRole("heading", { name: "Start with a health check" })
    ).toBeDefined();
    expect(
      screen.getByRole("link", { name: "Open financial workspace" }).getAttribute("href")
    ).toBe("/app/finadvisor");
  });

  it("surfaces report loading errors and retries on request", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "unavailable" }), { status: 503 })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ items: [] }), { status: 200 })
      );

    renderDashboard();

    expect(await screen.findByRole("alert")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => {
      expect(fetch).toHaveBeenCalledTimes(2);
    });
    expect(
      await screen.findByRole("heading", { name: "Start with a health check" })
    ).toBeDefined();
  });
});

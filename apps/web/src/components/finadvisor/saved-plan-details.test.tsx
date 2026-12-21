import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  session: {
    status: "authenticated",
    data: null as
      | { accessToken: string; user: { role: string } }
      | null
  },
  push: vi.fn()
}));

vi.mock("next-auth/react", () => ({
  useSession: () => mocks.session
}));

vi.mock("@/i18n/navigation", async () => {
  const React = await import("react");
  return {
    Link: ({
      children,
      href,
      ...props
    }: {
      children: React.ReactNode;
      href: string;
      [key: string]: unknown;
    }) => React.createElement("a", { href, ...props }, children),
    useRouter: () => ({ push: mocks.push })
  };
});

vi.mock("@/components/finadvisor/plan-wizard", () => ({
  planResultSchema: { parse: (value: unknown) => value }
}));

vi.mock("@/components/finadvisor/reports-panel", () => ({
  ReportsPanel: ({
    planResult
  }: {
    planResult: { plan_id: string };
  }) => <p data-testid="saved-plan-report">Loaded {planResult.plan_id}</p>
}));

import enMessages from "@/messages/en.json";
import { SavedPlanDetails } from "./saved-plan-details";

describe("saved plan details", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  beforeEach(() => {
    mocks.session.status = "authenticated";
    mocks.session.data = {
      accessToken: "owner-token",
      user: { role: "tadbirkor" }
    };
    mocks.push.mockReset();
  });

  it("loads the requested plan using the signed-in owner's session", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({
        plan_id: "saved-plan",
        business_name: "Saved Bistro",
        location: "Tashkent",
        sector_id: "restaurant_cafe",
        inputs: {},
        created_at: "2026-01-01T00:00:00Z",
        generated_plan: { plan_id: "saved-plan", version: 1 }
      })
    );
    vi.stubGlobal("fetch", fetchMock);

    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <SavedPlanDetails planId="saved-plan" />
      </NextIntlClientProvider>
    );

    expect(await screen.findByText("Saved Bistro")).toBeDefined();
    const report = await screen.findByTestId("saved-plan-report");
    expect(report.textContent).toContain("saved-plan");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/plans/saved-plan",
      expect.objectContaining({
        headers: { Authorization: "Bearer owner-token" },
        cache: "no-store"
      })
    );
  });

  it("shows a saved sector draft without presenting it as a generated report", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json({
          plan_id: "draft-plan",
          business_name: "Draft Bistro",
          location: "Tashkent",
          sector_id: "restaurant_cafe",
          inputs: { stage: "idea" },
          created_at: "2026-01-01T00:00:00Z",
          generated_plan: null
        })
      )
    );

    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <SavedPlanDetails planId="draft-plan" />
      </NextIntlClientProvider>
    );

    expect(await screen.findByText("Draft saved to your account")).toBeDefined();
    expect(screen.getByText("Draft Bistro")).toBeDefined();
    expect(screen.getByRole("button", { name: "Open plan builder" })).toBeDefined();
    expect(screen.queryByTestId("saved-plan-report")).toBeNull();
  });
});

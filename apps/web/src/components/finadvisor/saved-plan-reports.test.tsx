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
  }) => <p data-testid="loaded-report">Report for {planResult.plan_id}</p>
}));

import enMessages from "@/messages/en.json";
import { SavedPlanReports } from "./saved-plan-reports";

describe("saved plan reports", () => {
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

  it("loads the signed-in owner's plan list and report", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(
        Response.json({
          items: [
            {
              id: "saved-plan",
              business_name: "Saved Bistro",
              location: "Tashkent",
              sector_id: "restaurant_cafe",
              created_at: "2026-01-01T00:00:00Z"
            }
          ]
        })
      )
      .mockResolvedValueOnce(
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
        <SavedPlanReports />
      </NextIntlClientProvider>
    );

    const report = await screen.findByTestId("loaded-report");
    expect(report.textContent).toContain("saved-plan");
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "/api/plans/mine",
      expect.objectContaining({
        headers: { Authorization: "Bearer owner-token" },
        cache: "no-store"
      })
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "/api/plans/saved-plan",
      expect.objectContaining({
        headers: { Authorization: "Bearer owner-token" },
        cache: "no-store"
      })
    );
  });

  it("explains when a saved draft is waiting for its generated report", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(
        Response.json({
          items: [
            {
              id: "draft-plan",
              business_name: "Draft Bistro",
              location: "Tashkent",
              sector_id: "restaurant_cafe",
              created_at: "2026-01-01T00:00:00Z"
            }
          ]
        })
      )
      .mockResolvedValueOnce(
        Response.json({
          plan_id: "draft-plan",
          business_name: "Draft Bistro",
          location: "Tashkent",
          sector_id: "restaurant_cafe",
          inputs: { stage: "idea" },
          created_at: "2026-01-01T00:00:00Z",
          generated_plan: null
        })
      );
    vi.stubGlobal("fetch", fetchMock);

    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <SavedPlanReports />
      </NextIntlClientProvider>
    );

    expect(
      await screen.findByText("Draft saved to your account")
    ).toBeDefined();
    expect(
      screen.getByRole("button", { name: "Open plan builder" })
    ).toBeDefined();
  });

  it("shows a sign-in action instead of requesting another user's plans", async () => {
    mocks.session.status = "unauthenticated";
    mocks.session.data = null;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <SavedPlanReports />
      </NextIntlClientProvider>
    );

    expect(
      await screen.findByRole("link", { name: "Sign in" })
    ).toBeDefined();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

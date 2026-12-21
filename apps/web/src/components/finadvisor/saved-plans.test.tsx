import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  session: {
    status: "authenticated",
    data: null as
      | { accessToken: string; user: { role: string } }
      | null
  }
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
    }) => React.createElement("a", { href, ...props }, children)
  };
});

import enMessages from "@/messages/en.json";
import { SavedPlans } from "./saved-plans";

describe("saved plans", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  beforeEach(() => {
    mocks.session.status = "authenticated";
    mocks.session.data = {
      accessToken: "owner-token",
      user: { role: "tadbirkor" }
    };
  });

  it("renders plans returned by the authenticated, owner-scoped API", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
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
    );
    vi.stubGlobal("fetch", fetchMock);

    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <SavedPlans />
      </NextIntlClientProvider>
    );

    const planLink = await screen.findByRole("link", { name: /Saved Bistro/ });
    expect(planLink.getAttribute("href")).toBe("/plans/saved-plan");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/plans/mine",
      expect.objectContaining({
        headers: { Authorization: "Bearer owner-token" },
        cache: "no-store"
      })
    );
  });

  it("requires sign-in rather than showing fabricated plan examples", async () => {
    mocks.session.status = "unauthenticated";
    mocks.session.data = null;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <SavedPlans />
      </NextIntlClientProvider>
    );

    expect(
      await screen.findByText("Sign in to view business plans saved to your account.")
    ).toBeDefined();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("runs the inline create-plan action when embedded in the FinAdvisor workspace", async () => {
    const fetchMock = vi.fn().mockResolvedValue(Response.json({ items: [] }));
    const onCreatePlan = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <SavedPlans embedded onCreatePlan={onCreatePlan} />
      </NextIntlClientProvider>
    );

    fireEvent.click(
      (await screen.findAllByRole("button", { name: "Create new plan" }))[0]
    );
    expect(onCreatePlan).toHaveBeenCalledOnce();
  });
});

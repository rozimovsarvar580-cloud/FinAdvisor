import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

vi.mock("next/dynamic", () => ({ default: () => () => null }));
vi.mock("next-auth/react", () => ({
  useSession: () => ({ data: { accessToken: "test-token" } })
}));

import { AdvisorHub } from "./advisor-hub";

function renderHub() {
  return render(
    <NextIntlClientProvider
      locale="en"
      messages={enMessages as unknown as AbstractIntlMessages}
    >
      <AdvisorHub />
    </NextIntlClientProvider>
  );
}

describe("AdvisorHub", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn()
        .mockResolvedValueOnce(Response.json({ items: [] }))
        .mockResolvedValueOnce(Response.json({ items: [] }))
        .mockResolvedValueOnce(Response.json({ items: [] }))
    );
  });

  it("shows all five localized advisor areas", async () => {
    renderHub();

    expect(await screen.findByRole("tab", { name: "Finance" })).toBeDefined();
    expect(screen.getByRole("tab", { name: "Market" })).toBeDefined();
    expect(screen.getByRole("tab", { name: "Competitors" })).toBeDefined();
    expect(screen.getByRole("tab", { name: "Customers" })).toBeDefined();
    expect(screen.getByRole("tab", { name: "Growth plan" })).toBeDefined();
  });

  it("opens a guided market workflow and shows an example", async () => {
    renderHub();
    fireEvent.click(await screen.findByRole("tab", { name: "Market" }));

    expect(
      await screen.findByText(
        "Example: A local business in Tashkent serving nearby office workers."
      )
    ).toBeDefined();
    expect(screen.getByLabelText("Business type or sector")).toBeDefined();
    expect(screen.getByRole("button", { name: "Generate report" })).toBeDefined();
  });

  it("creates a sourced market report and displays assumptions", async () => {
    const report = {
      id: "market-report",
      type: "market_brief",
      input: {},
      output: { summary: "Review the supplied offer with local customers." },
      sources: [{ url: "https://example.test/market", title: "Market source" }],
      assumptions: ["The target customers are as described by the owner."],
      created_at: "2026-12-10T00:00:00Z"
    };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(Response.json({ items: [] }))
      .mockResolvedValueOnce(Response.json({ items: [] }))
      .mockResolvedValueOnce(Response.json({ items: [] }))
      .mockResolvedValueOnce(Response.json(report, { status: 201 }))
      .mockResolvedValueOnce(Response.json({ items: [report] }));
    vi.stubGlobal("fetch", fetchMock);
    renderHub();
    fireEvent.click(await screen.findByRole("tab", { name: "Market" }));
    fireEvent.change(screen.getByLabelText("Business type or sector"), {
      target: { value: "Cafe" }
    });
    fireEvent.change(screen.getByLabelText("City or area"), {
      target: { value: "Tashkent" }
    });
    fireEvent.change(screen.getByLabelText("Target customers"), {
      target: { value: "Nearby office workers" }
    });
    fireEvent.change(screen.getByLabelText("Product or service"), {
      target: { value: "Lunch service" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Generate report" }));

    expect(
      await screen.findByText("Review the supplied offer with local customers.")
    ).toBeDefined();
    expect(screen.getByText("Sources")).toBeDefined();
    expect(screen.getByText("Assumptions")).toBeDefined();
    const requestInit = fetchMock.mock.calls[3][1] as RequestInit;
    expect(JSON.parse(String(requestInit.body))).toMatchObject({
      sector: "Cafe",
      location: "Tashkent",
      target_customer: "Nearby office workers",
      offer: "Lunch service",
      locale: "en"
    });
  });
});

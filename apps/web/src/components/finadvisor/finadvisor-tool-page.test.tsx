import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { describe, expect, it, vi } from "vitest";

vi.mock("@/components/finadvisor/what-if-panel", () => ({
  WhatIfPanel: () => <div data-testid="tool-content">Scenario calculator</div>
}));
vi.mock("@/components/finadvisor/plan-analyzer", () => ({
  PlanAnalyzer: () => <div data-testid="tool-content">Plan analyzer</div>
}));
vi.mock("@/components/finadvisor/ai-chat-panel", () => ({
  AIChatPanel: () => <div data-testid="tool-content">AI chat</div>
}));
vi.mock("@/components/finadvisor/advisor-hub", () => ({
  AdvisorHub: () => <div data-testid="tool-content">Advisor hub</div>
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
import { FinAdvisorToolPage, type FinAdvisorTool } from "./finadvisor-tool-page";

const toolCases: {
  tool: FinAdvisorTool;
  title: string;
  content: string;
}[] = [
  { tool: "what-if", title: "What-if scenario", content: "Scenario calculator" },
  { tool: "plan-analysis", title: "Plan analyzer", content: "Plan analyzer" },
  { tool: "ai-chat", title: "AI chat", content: "AI chat" },
  { tool: "advisor-hub", title: "Advisor hub", content: "Advisor hub" }
];

describe("FinAdvisor tool pages", () => {
  it.each(toolCases)(
    "renders the dedicated $tool page with its tool content",
    ({ tool, title, content }) => {
      render(
        <NextIntlClientProvider
          locale="en"
          messages={enMessages as unknown as AbstractIntlMessages}
        >
          <FinAdvisorToolPage tool={tool} />
        </NextIntlClientProvider>
      );

      expect(screen.getByRole("heading", { name: title })).toBeDefined();
      expect(screen.getByTestId("tool-content").textContent).toBe(content);
    }
  );
});

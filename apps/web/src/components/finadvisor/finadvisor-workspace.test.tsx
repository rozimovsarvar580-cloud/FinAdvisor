import type { ReactNode } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

vi.mock("@/components/workspace/ai-home", () => ({
  AIHome: () => (
    <section aria-label="AI home">
      <textarea aria-label="AI prompt" id="finadvisor-chat-input" />
    </section>
  )
}));
vi.mock("@/components/finadvisor/saved-plans", () => ({
  SavedPlans: ({
    onCreatePlan
  }: {
    onCreatePlan: () => void;
  }) => (
    <section>
      <h1>Your saved plans</h1>
      <button onClick={onCreatePlan} type="button">
        Create new plan
      </button>
    </section>
  )
}));
vi.mock("@/components/workspace/history", () => ({
  WorkspaceHistory: () => <section aria-label="Business history" />
}));
vi.mock("@/i18n/navigation", () => ({
  Link: ({
    children,
    href,
    ...props
  }: React.AnchorHTMLAttributes<HTMLAnchorElement> & {
    children: ReactNode;
    href: string;
  }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
  useRouter: () => ({ push: vi.fn() })
}));

import { FinAdvisorWorkspace } from "./finadvisor-workspace";

describe("FinAdvisor workspace", () => {
  it("shows the general financial advice disclaimer", () => {
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <FinAdvisorWorkspace />
      </NextIntlClientProvider>
    );

    expect(
      screen.getByText(
        "FinAdvisor information is for general purposes and does not replace financial, tax, or legal advice."
      )
    ).toBeDefined();
  });

  it("shows dashboard shortcuts instead of the old form wizard", () => {
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <FinAdvisorWorkspace />
      </NextIntlClientProvider>
    );

    expect(
      screen.getByRole("heading", { name: "Your saved plans" })
    ).toBeDefined();
    expect(screen.queryByRole("tablist")).toBeNull();
  });

  it("focuses the AI composer when creating a plan from saved plans", () => {
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <FinAdvisorWorkspace />
      </NextIntlClientProvider>
    );

    expect(screen.getByRole("heading", { name: "Your saved plans" })).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Create new plan" }));
    expect(document.activeElement).toBe(
      screen.getByRole("textbox", { name: "AI prompt" })
    );
  });
});

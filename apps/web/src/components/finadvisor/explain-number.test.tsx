import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import type { AbstractIntlMessages } from "use-intl";
import { describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

vi.mock("next-auth/react", () => ({
  useSession: () => ({ data: { accessToken: "test-token" } })
}));

import { ExplainNumber, GlossaryTerm } from "./explain-number";

const explanation = {
  formula: "DSCR = annual_operating_cash_flow / annual_debt_service",
  inputs: {
    annual_operating_cash_flow: "120000",
    annual_debt_service: "100000"
  }
};

function renderWithIntl(component: ReactNode) {
  return render(
    <NextIntlClientProvider
      locale="en"
      messages={enMessages as unknown as AbstractIntlMessages}
    >
      {component}
    </NextIntlClientProvider>
  );
}

describe("ExplainNumber", () => {
  it("shows supplied calculation steps and glossary definitions without AI", () => {
    renderWithIntl(
      <>
        <GlossaryTerm term="dscr">DSCR</GlossaryTerm>
        <ExplainNumber explanation={explanation} label="DSCR" value="1.2" />
      </>
    );

    expect(
      screen.getByLabelText(
        "Annual operating cash flow divided by annual debt service. Below 1 means cash flow is less than scheduled debt payments."
      )
    ).toBeTruthy();
    fireEvent.click(screen.getByText("Explain DSCR"));

    expect(screen.getByText("1.2")).toBeTruthy();
    expect(screen.getByText(explanation.formula)).toBeTruthy();
    expect(screen.getByText("Annual operating cash flow: 120000")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Rephrase with AI" })).toBeTruthy();
  });

  it("shows the optional AI rephrase when the provider responds", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json({ text: "Cash flow is greater than scheduled debt payments." })
      )
    );
    renderWithIntl(
      <ExplainNumber explanation={explanation} label="DSCR" value="1.2" />
    );

    fireEvent.click(screen.getByText("Explain DSCR"));
    fireEvent.click(screen.getByRole("button", { name: "Rephrase with AI" }));

    expect(
      await screen.findByText("Cash flow is greater than scheduled debt payments.")
    ).toBeTruthy();
  });
});

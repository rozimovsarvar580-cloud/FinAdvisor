import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import type { AbstractIntlMessages } from "use-intl";
import { describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

vi.mock("next-auth/react", () => ({
  useSession: () => ({ data: null })
}));

import { CalculatorsPanel } from "./calculators-panel";
import { WhatIfPanel } from "./what-if-panel";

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

describe("calculator explanations", () => {
  it("shows finance-engine details for the break-even calculator", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json({
          calculation_type: "break-even",
          result: {
            break_even_revenue: "200.00",
            contribution_margin_ratio: "0.5"
          },
          explanation: {
            formula: "break_even_revenue = fixed_costs / margin_ratio",
            inputs: { fixed_costs: "100", margin_ratio: "0.5" }
          }
        })
      )
    );
    renderWithIntl(<CalculatorsPanel />);

    fireEvent.change(screen.getByLabelText("Monthly fixed costs (UZS)"), {
      target: { value: "100" }
    });
    fireEvent.change(screen.getByLabelText("Variable costs (%)"), {
      target: { value: "50" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Calculate" }));

    fireEvent.click(await screen.findByText("Explain Break-even"));
    expect(
      screen.getByText("break_even_revenue = fixed_costs / margin_ratio")
    ).toBeTruthy();
  });

  it("shows finance-engine details for the target-revenue scenario", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json({
          calculation_type: "reverse-revenue",
          result: {
            required_revenue: "250.00",
            contribution_margin_ratio: "0.6"
          },
          explanation: {
            formula: "required_revenue = (target_profit + fixed_costs) / margin_ratio",
            inputs: {
              target_profit: "50",
              fixed_costs: "100",
              margin_ratio: "0.6"
            }
          }
        })
      )
    );
    renderWithIntl(<WhatIfPanel />);

    fireEvent.change(screen.getByLabelText("Target monthly profit (UZS)"), {
      target: { value: "50" }
    });
    fireEvent.change(screen.getByLabelText("Monthly fixed costs (UZS)"), {
      target: { value: "100" }
    });
    fireEvent.change(screen.getByLabelText("Variable costs (%)"), {
      target: { value: "40" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Calculate scenario" }));

    fireEvent.click(await screen.findByText("Explain Required monthly revenue"));
    expect(
      screen.getByText(
        "required_revenue = (target_profit + fixed_costs) / margin_ratio"
      )
    ).toBeTruthy();
  });
});

import { describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NOT_FOUND");
  },
  redirect: (href: string) => {
    throw new Error(`REDIRECT:${href}`);
  }
}));

import CalculatorPage from "./[locale]/calculators/[type]/page";
import CalculatorsPage from "./[locale]/calculators/page";
import ReportsPage from "./[locale]/app/reports/page";
import ToolPage from "./[locale]/app/tools/[tool]/page";
import AnalysisPage from "./[locale]/analysis/[planId]/page";
import NewPlanPage from "./[locale]/plans/new/page";
import WizardPage from "./[locale]/wizard/page";
import WizardStepsPage from "./[locale]/wizard/steps/page";

describe("legacy business-tool routes", () => {
  it.each([
    ["calculator index", () => CalculatorsPage({ params: Promise.resolve({ locale: "en" }) })],
    [
      "calculator detail",
      () =>
        CalculatorPage({
          params: Promise.resolve({ locale: "en", type: "loan" })
        })
    ],
    ["wizard", () => WizardPage({ params: Promise.resolve({ locale: "en" }) })],
    [
      "wizard steps",
      () => WizardStepsPage({ params: Promise.resolve({ locale: "en" }) })
    ],
    ["reports", () => ReportsPage({ params: Promise.resolve({ locale: "en" }) })],
    [
      "plan creation",
      () => NewPlanPage({ params: Promise.resolve({ locale: "en" }) })
    ],
    [
      "plan analysis",
      () =>
        AnalysisPage({
          params: Promise.resolve({ locale: "en", planId: "plan-1" })
        })
    ],
    [
      "dedicated FinAdvisor tools",
      () =>
        ToolPage({
          params: Promise.resolve({ locale: "en", tool: "what-if" })
        })
    ]
  ])("redirects %s to the AI workspace", async (_label, route) => {
    await expect(route()).rejects.toThrow("REDIRECT:/en/app/finadvisor");
  });

  it("keeps unknown tool routes as not found", async () => {
    await expect(
      ToolPage({
        params: Promise.resolve({ locale: "en", tool: "unknown" })
      })
    ).rejects.toThrow("NOT_FOUND");
  });
});

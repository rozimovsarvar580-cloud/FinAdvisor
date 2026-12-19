import { describe, expect, it } from "vitest";

import ReportsPage from "./page";
import { SavedPlanReports } from "@/components/finadvisor/saved-plan-reports";

describe("reports route", () => {
  it("passes the selected saved-plan id to the reports workspace", async () => {
    const page = await ReportsPage({
      searchParams: { planId: "saved-plan" }
    });

    expect(page.type).toBe(SavedPlanReports);
    expect(page.props.requestedPlanId).toBe("saved-plan");
  });
});

import { describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("not found");
  }
}));

import PlanDetailsPage, { generateStaticParams } from "./page";
import { SavedPlanDetails } from "@/components/finadvisor/saved-plan-details";

describe("saved plan details route", () => {
  it("uses the owner-backed plan details page for a localized plan id", async () => {
    const page = await PlanDetailsPage({
      params: Promise.resolve({ locale: "en", planId: "saved-plan" })
    });

    expect(page.type).toBe(SavedPlanDetails);
    expect(page.props.planId).toBe("saved-plan");
  });

  it("provides a localized static fallback", () => {
    expect(generateStaticParams()).toContainEqual({
      locale: "uz",
      planId: "plan-001"
    });
  });

  it("rejects unknown locales or an empty plan id", async () => {
    await expect(
      PlanDetailsPage({
        params: Promise.resolve({ locale: "fr", planId: "saved-plan" })
      })
    ).rejects.toThrow("not found");
    await expect(
      PlanDetailsPage({
        params: Promise.resolve({ locale: "en", planId: "" })
      })
    ).rejects.toThrow("not found");
  });
});

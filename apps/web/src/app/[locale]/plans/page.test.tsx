import { describe, expect, it } from "vitest";

import PlansPage from "./page";
import { SavedPlans } from "@/components/finadvisor/saved-plans";

describe("business plans route", () => {
  it("renders the account-backed saved plans view for a supported locale", async () => {
    const page = await PlansPage({
      params: Promise.resolve({ locale: "uz" })
    });

    expect(page.type).toBe(SavedPlans);
  });
});

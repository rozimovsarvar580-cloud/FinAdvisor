import { describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  notFound: vi.fn(() => {
    throw new Error("not found");
  }),
  redirect: vi.fn()
}));

vi.mock("next/navigation", () => mocks);

import AnalysisPage from "./page";

describe("legacy analysis route", () => {
  it("redirects to the functional plan analyzer instead of showing sample results", async () => {
    await AnalysisPage({
      params: Promise.resolve({ locale: "en", planId: "legacy-id" })
    });

    expect(mocks.redirect).toHaveBeenCalledWith(
      "/en/app/tools/plan-analysis"
    );
  });

  it("rejects unsupported locales", async () => {
    await expect(
      AnalysisPage({
        params: Promise.resolve({ locale: "fr", planId: "legacy-id" })
      })
    ).rejects.toThrow("not found");
  });
});

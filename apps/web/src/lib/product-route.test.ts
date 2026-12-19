import { describe, expect, it } from "vitest";

import { isProductRoutePath } from "./product-route";

describe("product route detection", () => {
  it.each([
    "/uz/app/home",
    "/uz/calculators/startup-cost",
    "/uz/dashboard/settings",
    "/uz/desktop-agent",
    "/uz/status",
    "/uz/plans",
    "/uz/analysis/plan-001"
  ])("uses the product header for %s", (pathname) => {
    expect(isProductRoutePath(pathname)).toBe(true);
  });

  it.each(["/uz", "/uz/pricing", "/uz/about", "/uz/login", null])(
    "keeps the public header for %s",
    (pathname) => {
      expect(isProductRoutePath(pathname)).toBe(false);
    }
  );
});

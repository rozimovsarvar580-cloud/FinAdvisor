import { describe, expect, it } from "vitest";

import { findSectorSummary, getSectorRegistry } from "./sector-registry";

describe("sector registry", () => {
  it("reads localized sector names and revenue models from the finance registry", () => {
    const sectors = getSectorRegistry();

    expect(sectors.length).toBeGreaterThan(1);
    expect(findSectorSummary("restaurant_cafe")).toMatchObject({
      id: "restaurant_cafe",
      names: {
        en: "Restaurant or cafe",
        ru: "Ресторан или кафе",
        uz: "Restoran yoki kafe"
      },
      revenueModelType: "capacity_utilization"
    });
    expect(new Set(sectors.map((sector) => sector.id)).size).toBe(sectors.length);
  });

  it("does not resolve unknown sector identifiers", () => {
    expect(findSectorSummary("unregistered_sector")).toBeUndefined();
  });
});

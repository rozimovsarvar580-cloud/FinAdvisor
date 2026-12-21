import { describe, expect, it } from "vitest";

import {
  buildMetadata,
  buildProductStructuredData,
<<<<<<< HEAD
  buildSitemapEntries
} from "./site-metadata";
=======
  buildSectorMetadata,
  buildSectorStructuredData,
  buildSitemapEntries
} from "./site-metadata";
import { getSectorRegistry } from "./sector-registry";
>>>>>>> loop/work

describe("buildMetadata", () => {
  it("includes locale-specific canonical metadata and alternates", () => {
    const metadata = buildMetadata({ locale: "ru", pathname: "/pricing" });

    expect(metadata.title).toContain("FinAdvisor");
    expect(metadata.alternates?.canonical).toContain("/ru/pricing");
    expect(metadata.alternates?.languages?.en).toContain("/en/pricing");
    expect(metadata.openGraph?.locale).toBe("ru");
    expect(metadata.title).toContain("Управляйте бизнесом уверенно, опираясь на цифры");
<<<<<<< HEAD
    expect(metadata.description).toContain("Составьте финансовый план ресторана");
=======
    expect(metadata.description).toContain("Составьте финансовый план для своего бизнеса");
>>>>>>> loop/work
  });
});

describe("buildProductStructuredData", () => {
  it("returns localized product structured data without invented pricing", () => {
    const data = buildProductStructuredData("uz");

    expect(data["@type"]).toBe("SoftwareApplication");
    expect(data.inLanguage).toBe("uz");
    expect(data.url).toContain("/uz");
<<<<<<< HEAD
    expect(data.description).toContain("Restoraningiz uchun moliyaviy reja");
    expect(data).not.toHaveProperty("offers");
=======
    expect(data.description).toContain("Biznesingiz uchun moliyaviy reja");
    expect(data).not.toHaveProperty("offers");
  });
});

describe("sector landing metadata", () => {
  it("provides localized canonical metadata and page structured data", () => {
    const metadata = buildSectorMetadata("ru", "retail_shop", "Розничный магазин");
    const data = buildSectorStructuredData(
      "ru",
      "retail_shop",
      "Розничный магазин"
    );

    expect(metadata.alternates?.canonical).toContain(
      "/ru/business-plan/retail_shop"
    );
    expect(metadata.alternates?.languages?.en).toContain(
      "/en/business-plan/retail_shop"
    );
    expect(metadata.description).toContain("Розничный магазин");
    expect(data["@type"]).toBe("WebPage");
    expect(data.inLanguage).toBe("ru");
    expect(data.breadcrumb["@type"]).toBe("BreadcrumbList");
>>>>>>> loop/work
  });
});

describe("buildSitemapEntries", () => {
  it("returns one sitemap entry per locale and route", () => {
    const sectors = getSectorRegistry();
    const entries = buildSitemapEntries(sectors.map(({ id }) => id));

    expect(entries.length).toBeGreaterThan(6);
    expect(entries.some((entry) => entry.url.includes("/uz/"))).toBe(true);
    expect(entries.some((entry) => entry.url.includes("/ru/pricing"))).toBe(true);
    expect(entries.some((entry) => entry.url.includes("/en/changelog"))).toBe(true);
    expect(entries.some((entry) => entry.url.includes("/uz/status"))).toBe(true);
    expect(entries.some((entry) => entry.url.includes("/ru/investor"))).toBe(true);
    for (const sector of sectors) {
      expect(entries.some((entry) =>
        entry.url.includes(`/en/business-plan/${sector.id}`)
      )).toBe(true);
    }
  });
});

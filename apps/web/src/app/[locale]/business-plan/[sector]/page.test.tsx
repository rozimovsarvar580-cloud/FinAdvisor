import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import SectorLandingPage, {
  generateMetadata,
  generateStaticParams
} from "./page";

vi.mock("next-intl/server", () => ({
  getTranslations: async ({ namespace }: { namespace: string }) => {
    if (
      namespace === "finadvisor.wizard.sector.revenueFields" ||
      namespace === "sectorLanding.sampleValues"
    ) {
      return (key: string) =>
        namespace === "sectorLanding.sampleValues" ? `Example ${key}` : key;
    }
    return (key: string, values?: Record<string, string>) =>
      values?.sector ? `${key}: ${values.sector}` : key;
  }
}));

describe("sector landing page", () => {
  it("generates params and localized metadata from the sector registry", async () => {
    const params = generateStaticParams();
    const metadata = await generateMetadata({
      params: { locale: "en", sector: "retail_shop" }
    });

    expect(params).toContainEqual({ sector: "retail_shop" });
    expect(metadata.alternates?.canonical).toContain(
      "/en/business-plan/retail_shop"
    );
  });

  it("labels example input categories and links to the preselected wizard", async () => {
    render(
      await SectorLandingPage({
        params: { locale: "en", sector: "retail_shop" }
      })
    );

    expect(
      screen.getByRole("heading", { name: "title: Retail shop" })
    ).toBeDefined();
    expect(screen.getByRole("heading", { name: "exampleTitle" })).toBeDefined();
    expect(screen.getByText("unitsPerMonth")).toBeDefined();
    expect(screen.getByText("Example unitsPerMonth")).toBeDefined();
    expect(screen.getAllByText("exampleTag")).toHaveLength(2);
    expect(
      screen.getByRole("link", { name: "startPlan" }).getAttribute("href")
    ).toBe("/en/app/finadvisor?sector=retail_shop");
    expect(document.querySelector('script[type="application/ld+json"]')).toBeTruthy();
  });
});

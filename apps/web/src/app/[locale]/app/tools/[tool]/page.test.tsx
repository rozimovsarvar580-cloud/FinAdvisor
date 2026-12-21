import { describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("not found");
  }
}));

import ToolPage, { generateStaticParams } from "./page";
import { FinAdvisorToolPage } from "@/components/finadvisor/finadvisor-tool-page";

describe("FinAdvisor tool routes", () => {
  it("generates localized routes for each dedicated tool", () => {
    const params = generateStaticParams();

    expect(params).toHaveLength(12);
    expect(params).toContainEqual({ locale: "uz", tool: "what-if" });
    expect(params).toContainEqual({ locale: "ru", tool: "plan-analysis" });
    expect(params).toContainEqual({ locale: "en", tool: "advisor-hub" });
  });

  it("renders a dedicated tool page for a supported route", async () => {
    const page = await ToolPage({
      params: Promise.resolve({ locale: "en", tool: "what-if" })
    });

    expect(page.type).toBe(FinAdvisorToolPage);
    expect(page.props.tool).toBe("what-if");
  });

  it("rejects unknown tools and locales", async () => {
    await expect(
      ToolPage({
        params: Promise.resolve({ locale: "en", tool: "unknown" })
      })
    ).rejects.toThrow("not found");
    await expect(
      ToolPage({
        params: Promise.resolve({ locale: "fr", tool: "what-if" })
      })
    ).rejects.toThrow("not found");
  });
});

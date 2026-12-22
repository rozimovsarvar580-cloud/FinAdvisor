import { describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("not found");
  },
  redirect: (url: string) => {
    throw new Error(`redirect:${url}`);
  }
}));

import ToolPage, { generateStaticParams } from "./page";

describe("FinAdvisor tool routes", () => {
  it("generates localized routes for each dedicated tool", () => {
    const params = generateStaticParams();

    expect(params).toHaveLength(12);
    expect(params).toContainEqual({ locale: "uz", tool: "what-if" });
    expect(params).toContainEqual({ locale: "ru", tool: "plan-analysis" });
    expect(params).toContainEqual({ locale: "en", tool: "advisor-hub" });
  });

  it("redirects supported tool routes to the AI workspace", async () => {
    await expect(
      ToolPage({
        params: Promise.resolve({ locale: "en", tool: "what-if" })
      })
    ).rejects.toThrow("redirect:/en/app/finadvisor");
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

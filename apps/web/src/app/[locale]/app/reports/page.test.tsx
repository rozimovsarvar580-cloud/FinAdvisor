import { describe, expect, it, vi } from "vitest";

import ReportsPage from "./page";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("not found");
  },
  redirect: (url: string) => {
    throw new Error(`redirect:${url}`);
  }
}));

describe("reports route", () => {
  it("redirects to the AI workspace", async () => {
    await expect(
      ReportsPage({ params: Promise.resolve({ locale: "en" }) })
    ).rejects.toThrow("redirect:/en/app/finadvisor");
  });
});

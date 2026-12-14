import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ getTranslations: vi.fn() }));
vi.mock("next-intl/server", () => ({
  getTranslations: mocks.getTranslations
}));

import WeeklyDigestUnsubscribePage from "./page";

afterEach(() => {
  vi.unstubAllGlobals();
  mocks.getTranslations.mockReset();
});

describe("weekly digest unsubscribe page", () => {
  it("uses the email token to unsubscribe and shows localized confirmation", async () => {
    mocks.getTranslations.mockResolvedValue((key: string) => {
      const messages: Record<string, string> = {
        unsubscribeTitle: "Weekly digest email preference",
        unsubscribeSuccess: "You have been unsubscribed from weekly digest emails.",
        unsubscribeError: "Unsubscribe failed."
      };
      return messages[key];
    });
    const fetchMock = vi.fn().mockResolvedValue(Response.json({ status: "unsubscribed" }));
    vi.stubGlobal("fetch", fetchMock);

    const page = await WeeklyDigestUnsubscribePage({
      params: { locale: "en" },
      searchParams: { token: "signed-token" }
    });
    render(page);

    expect(screen.getByRole("status").textContent).toBe(
      "You have been unsubscribed from weekly digest emails."
    );
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/weekly-digest/unsubscribe?token=signed-token",
      { cache: "no-store" }
    );
  });
});

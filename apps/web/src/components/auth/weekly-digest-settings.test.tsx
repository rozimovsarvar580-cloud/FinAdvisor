import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

import { WeeklyDigestSettings } from "./weekly-digest-settings";

const mocks = vi.hoisted(() => ({
  useSession: vi.fn(() => ({
    data: { user: { role: "tadbirkor" } }
  }))
}));
vi.mock("next-auth/react", () => ({ useSession: mocks.useSession }));

afterEach(() => {
  vi.unstubAllGlobals();
  mocks.useSession.mockReset();
  mocks.useSession.mockReturnValue({
    data: { user: { role: "tadbirkor" } }
  });
});

describe("weekly digest settings", () => {
  it("loads an opt-out default and saves the owner's explicit opt-in", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(Response.json({ opt_in: false }))
      .mockResolvedValueOnce(
        Response.json({ enabled: true, connected: false, provider: "email" })
      )
      .mockResolvedValueOnce(Response.json({ opt_in: true }));
    fetchMock.mockResolvedValueOnce(
      Response.json({ url: "https://t.me/finadvisor_test_bot?start=test-token" })
    );
    vi.stubGlobal("fetch", fetchMock);
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <WeeklyDigestSettings />
      </NextIntlClientProvider>
    );

    const checkbox = await screen.findByLabelText(
      "Send me a weekly business digest"
    );
    expect(checkbox).toHaveProperty("checked", false);
    fireEvent.click(checkbox);
    fireEvent.click(screen.getByRole("button", { name: "Save digest preference" }));

    expect(await screen.findByText("Digest preference saved.")).toBeTruthy();
    expect(fetchMock).toHaveBeenNthCalledWith(
      3,
      "/api/weekly-digest/preferences",
      expect.objectContaining({
        method: "PUT",
        body: JSON.stringify({ opt_in: true })
      })
    );

    fireEvent.click(screen.getByRole("button", { name: "Link Telegram" }));
    const telegramLink = await screen.findByRole("link", {
      name: "Open Telegram to finish linking"
    });
    expect(telegramLink.getAttribute("href")).toBe(
      "https://t.me/finadvisor_test_bot?start=test-token"
    );
  });
});

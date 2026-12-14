import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

import { AcceptInvitation } from "./accept-invitation";

const mocks = vi.hoisted(() => ({
  useSession: vi.fn(() => ({
    data: {
      accessToken: "accountant-token",
      user: { role: "buxgalter" }
    },
    status: "authenticated"
  }))
}));
vi.mock("next-auth/react", () => ({ useSession: mocks.useSession }));

afterEach(() => {
  vi.unstubAllGlobals();
  mocks.useSession.mockReset();
  mocks.useSession.mockReturnValue({
    data: { accessToken: "accountant-token", user: { role: "buxgalter" } },
    status: "authenticated"
  });
});

describe("team invitation acceptance", () => {
  it("submits the emailed token and displays successful acceptance", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ status: "accepted" })
    );
    vi.stubGlobal("fetch", fetchMock);
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <AcceptInvitation locale="en" token="single-use-invite-token" />
      </NextIntlClientProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: "Accept invitation" }));

    await waitFor(() => {
      expect(screen.getByRole("status").textContent).toBe(
        "You joined the business team."
      );
    });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/team/invitations/accept",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ token: "single-use-invite-token" })
      })
    );
  });
});

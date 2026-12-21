import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

import { TeamPanel } from "./team-panel";

const mocks = vi.hoisted(() => ({
  useSession: vi.fn(() => ({
    data: {
      accessToken: "owner-token",
      user: { role: "tadbirkor" }
    },
    status: "authenticated"
  }))
}));
vi.mock("next-auth/react", () => ({ useSession: mocks.useSession }));

afterEach(() => {
  vi.unstubAllGlobals();
  mocks.useSession.mockReset();
  mocks.useSession.mockReturnValue({
    data: { accessToken: "owner-token", user: { role: "tadbirkor" } },
    status: "authenticated"
  });
});

function renderTeamPanel() {
  return render(
    <NextIntlClientProvider
      locale="en"
      messages={enMessages as unknown as AbstractIntlMessages}
    >
      <TeamPanel locale="en" />
    </NextIntlClientProvider>
  );
}

describe("team panel", () => {
  it("sends an invitation, lists it, and revokes accountant access", async () => {
    const pending = {
      id: "invite-1",
      email: "accountant@example.com",
      role: "buxgalter",
      status: "pending",
      created_at: "2026-12-12T10:00:00Z",
      expires_at: "2026-12-19T10:00:00Z",
      accepted_at: null
    };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        Response.json({ items: [], seat_limit: 3, used_seats: 1 })
      )
      .mockResolvedValueOnce(Response.json(pending, { status: 201 }))
      .mockResolvedValueOnce(
        Response.json({ items: [pending], seat_limit: 3, used_seats: 2 })
      )
      .mockResolvedValueOnce(Response.json({ status: "revoked" }))
      .mockResolvedValueOnce(
        Response.json({
          items: [{ ...pending, status: "revoked" }],
          seat_limit: 3,
          used_seats: 1
        })
      );
    vi.stubGlobal("fetch", fetchMock);
    renderTeamPanel();

    const email = await screen.findByLabelText("Accountant email");
    fireEvent.change(email, { target: { value: "accountant@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Send invitation" }));

    expect(await screen.findByText("Invitation sent by email.")).toBeTruthy();
    expect(await screen.findByText("2 of 3 seats used")).toBeTruthy();
    expect(fetchMock.mock.calls[1][1]).toEqual(
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ email: "accountant@example.com" })
      })
    );

    fireEvent.click(screen.getByRole("button", { name: "Revoke access" }));
    await waitFor(() => {
      expect(screen.getByText("Revoked")).toBeTruthy();
    });
    expect(fetchMock.mock.calls[3][1]).toEqual(
      expect.objectContaining({ method: "DELETE" })
    );
  });
});

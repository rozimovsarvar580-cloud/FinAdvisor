import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ getServerSession: vi.fn() }));
vi.mock("next-auth", () => ({ getServerSession: mocks.getServerSession }));
vi.mock("@/lib/auth", () => ({ authOptions: {} }));

import { forwardTeamRequest } from "./team-proxy";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

beforeEach(() => {
  mocks.getServerSession.mockReset();
});

describe("team API proxy", () => {
  it("requires a signed-in session", async () => {
    mocks.getServerSession.mockResolvedValue(null);
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await forwardTeamRequest(
      new Request("https://web.finadvisor.test/api/team/invitations"),
      "invitations",
      "GET"
    );

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("enforces same-origin writes before forwarding", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await forwardTeamRequest(
      new Request("https://web.finadvisor.test/api/team/invitations", {
        method: "POST",
        headers: { Origin: "https://attacker.example" },
        body: JSON.stringify({ email: "accountant@example.com" })
      }),
      "invitations",
      "POST"
    );

    expect(response.status).toBe(403);
    expect(mocks.getServerSession).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("forwards the authenticated invite request without exposing API credentials", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    mocks.getServerSession.mockResolvedValue({
      accessToken: "server-session-token"
    });
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ id: "invite-1" }, { status: 201 })
    );
    vi.stubGlobal("fetch", fetchMock);
    const body = JSON.stringify({ email: "accountant@example.com" });

    const response = await forwardTeamRequest(
      new Request("https://web.finadvisor.test/api/team/invitations", {
        method: "POST",
        headers: {
          Origin: "https://web.finadvisor.test",
          "Content-Type": "application/json"
        },
        body
      }),
      "invitations",
      "POST"
    );

    expect(response.status).toBe(201);
    expect(await response.json()).toEqual({ id: "invite-1" });
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/team/invitations",
      expect.objectContaining({
        method: "POST",
        headers: {
          Authorization: "Bearer server-session-token",
          "Content-Type": "application/json"
        },
        body,
        cache: "no-store"
      })
    );
  });
});

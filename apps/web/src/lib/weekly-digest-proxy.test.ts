import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ getServerSession: vi.fn() }));
vi.mock("next-auth", () => ({ getServerSession: mocks.getServerSession }));
vi.mock("@/lib/auth", () => ({ authOptions: {} }));

import {
  forwardWeeklyDigestPreferenceRequest,
  forwardWeeklyDigestUnsubscribeRequest,
  forwardTelegramRequest
} from "./weekly-digest-proxy";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

beforeEach(() => {
  mocks.getServerSession.mockReset();
});

describe("weekly digest API proxy", () => {
  it("requires a session to read email preferences", async () => {
    mocks.getServerSession.mockResolvedValue(null);
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await forwardWeeklyDigestPreferenceRequest(
      new Request("https://web.finadvisor.test/api/weekly-digest/preferences"),
      "GET"
    );

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("requires a same-origin authenticated request to manage Telegram linking", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ url: "https://t.me/finadvisor_bot?start=token" })
    );
    vi.stubGlobal("fetch", fetchMock);
    mocks.getServerSession.mockResolvedValue({ accessToken: "session-token" });

    const response = await forwardTelegramRequest(
      new Request("https://web.finadvisor.test/api/weekly-digest/telegram", {
        method: "POST",
        headers: { Origin: "https://web.finadvisor.test" }
      }),
      "POST"
    );

    expect(response.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/notifications/telegram/link",
      expect.objectContaining({
        method: "POST",
        headers: { Authorization: "Bearer session-token" },
        cache: "no-store"
      })
    );
  });

  it("protects preference updates with same-origin validation", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await forwardWeeklyDigestPreferenceRequest(
      new Request("https://web.finadvisor.test/api/weekly-digest/preferences", {
        method: "PUT",
        headers: { Origin: "https://attacker.example" },
        body: JSON.stringify({ opt_in: true })
      }),
      "PUT"
    );

    expect(response.status).toBe(403);
    expect(mocks.getServerSession).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("forwards the unsubscribe token without requiring a session", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ status: "unsubscribed" })
    );
    vi.stubGlobal("fetch", fetchMock);

    const response = await forwardWeeklyDigestUnsubscribeRequest(
      new Request(
        "https://web.finadvisor.test/api/weekly-digest/unsubscribe?token=signed-token",
        { method: "POST" }
      )
    );

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({ status: "unsubscribed" });
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/weekly-digest/unsubscribe?token=signed-token",
      expect.objectContaining({ method: "POST", cache: "no-store" })
    );
    expect(mocks.getServerSession).not.toHaveBeenCalled();
  });
});

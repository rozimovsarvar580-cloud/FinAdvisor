import { afterEach, describe, expect, it, vi } from "vitest";

import { GET } from "./route";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("AI status proxy", () => {
  it("requires authentication", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const response = await GET(new Request("https://web.test/api/ai/status"));

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("forwards the authenticated live status without caching", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.test");
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ connected: true, provider: "gemini", model: "model" })
    );
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET(
      new Request("https://web.test/api/ai/status", {
        headers: { Authorization: "Bearer token" }
      })
    );

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({
      connected: true,
      provider: "gemini",
      model: "model"
    });
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.test/ai/status",
      expect.objectContaining({
        cache: "no-store",
        headers: { Authorization: "Bearer token" }
      })
    );
  });
});

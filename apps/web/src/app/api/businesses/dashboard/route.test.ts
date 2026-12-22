import { afterEach, describe, expect, it, vi } from "vitest";

import { GET } from "./route";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("business dashboard overview proxy", () => {
  it("forwards the authenticated overview request", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.test");
    const body = { count: 0, items: [], comparison: [] };
    const fetchMock = vi.fn().mockResolvedValue(Response.json(body));
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET(
      new Request("https://web.test/api/businesses/dashboard", {
        headers: { Authorization: "Bearer token" }
      })
    );

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual(body);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.test/businesses/dashboard",
      expect.objectContaining({
        headers: { Authorization: "Bearer token" },
        cache: "no-store"
      })
    );
  });

  it("rejects requests without an access token", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET(
      new Request("https://web.test/api/businesses/dashboard")
    );

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

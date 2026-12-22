import { afterEach, describe, expect, it, vi } from "vitest";

import { GET } from "./route";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("business detail dashboard proxy", () => {
  it("encodes the business id and forwards the authenticated request", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.test");
    const body = { business_id: "biz/1" };
    const fetchMock = vi.fn().mockResolvedValue(Response.json(body));
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET(
      new Request("https://web.test/api/businesses/biz%2F1/dashboard", {
        headers: { Authorization: "Bearer token" }
      }),
      { params: { businessId: "biz/1" } }
    );

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual(body);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.test/businesses/biz%2F1/dashboard",
      expect.objectContaining({
        headers: { Authorization: "Bearer token" },
        cache: "no-store"
      })
    );
  });
});

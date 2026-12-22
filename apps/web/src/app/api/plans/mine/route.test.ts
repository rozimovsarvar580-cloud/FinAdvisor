import { afterEach, describe, expect, it, vi } from "vitest";

import { GET } from "./route";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("saved plan history proxy", () => {
  it("forwards the selected business filter with owner authorization", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    const fetchMock = vi.fn().mockResolvedValue(Response.json({ items: [] }));
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET(
      new Request("https://web.finadvisor.test/api/plans/mine?business_id=biz-1", {
        headers: { Authorization: "Bearer owner-token" }
      })
    );

    expect(response.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/plans/mine?business_id=biz-1",
      expect.objectContaining({
        headers: { Authorization: "Bearer owner-token" },
        cache: "no-store"
      })
    );
  });
});

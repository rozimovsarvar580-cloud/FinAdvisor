import { afterEach, describe, expect, it, vi } from "vitest";

import { PATCH, POST } from "./route";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("business detail proxy", () => {
  it("forwards owner-authorized rename requests", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.test");
    const updated = { id: "biz/1", name: "Updated" };
    const fetchMock = vi.fn().mockResolvedValue(Response.json(updated));
    vi.stubGlobal("fetch", fetchMock);
    const body = JSON.stringify({ name: "Updated" });

    const response = await PATCH(
      new Request("https://web.test/api/businesses/biz%2F1", {
        method: "PATCH",
        headers: {
          Authorization: "Bearer token",
          "Content-Type": "application/json"
        },
        body
      }),
      { params: { businessId: "biz/1" } }
    );

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual(updated);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.test/businesses/biz%2F1",
      expect.objectContaining({
        method: "PATCH",
        headers: {
          Authorization: "Bearer token",
          "Content-Type": "application/json"
        },
        body,
        cache: "no-store"
      })
    );
  });

  it("forwards archive requests without a request body", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.test");
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ id: "biz-1", archived_at: "2026-03-01T00:00:00Z" })
    );
    vi.stubGlobal("fetch", fetchMock);

    const response = await POST(
      new Request("https://web.test/api/businesses/biz-1", {
        method: "POST",
        headers: { Authorization: "Bearer token" }
      }),
      { params: { businessId: "biz-1" } }
    );

    expect(response.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.test/businesses/biz-1/archive",
      expect.objectContaining({
        method: "POST",
        headers: { Authorization: "Bearer token" },
        cache: "no-store"
      })
    );
  });

  it("rejects unauthenticated update requests", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await PATCH(
      new Request("https://web.test/api/businesses/biz-1", {
        method: "PATCH",
        body: JSON.stringify({ name: "Updated" })
      }),
      { params: { businessId: "biz-1" } }
    );

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

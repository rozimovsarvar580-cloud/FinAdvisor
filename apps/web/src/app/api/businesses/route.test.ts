import { afterEach, describe, expect, it, vi } from "vitest";

import { GET, POST } from "./route";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("businesses proxy", () => {
  it("requires authentication", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const response = await GET(new Request("https://web.test/api/businesses"));

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("forwards authenticated requests without caching", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.test");
    const businesses = [{ id: "b-1", name: "Bakery" }];
    const fetchMock = vi.fn().mockResolvedValue(Response.json(businesses));
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET(
      new Request("https://web.test/api/businesses", {
        headers: { Authorization: "Bearer token" }
      })
    );

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual(businesses);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.test/businesses",
      expect.objectContaining({
        cache: "no-store",
        headers: { Authorization: "Bearer token" }
      })
    );
  });

  it("creates an authenticated business through the API", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.test");
    const business = { id: "b-2", name: "Bakery" };
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json(business, { status: 201 })
    );
    vi.stubGlobal("fetch", fetchMock);
    const payload = JSON.stringify({
      name: "Bakery",
      sector_id: "restaurant_cafe",
      stage: "idea",
      short_description: null
    });

    const response = await POST(
      new Request("https://web.test/api/businesses", {
        method: "POST",
        headers: {
          Authorization: "Bearer token",
          "Content-Type": "application/json"
        },
        body: payload
      })
    );

    expect(response.status).toBe(201);
    expect(await response.json()).toEqual(business);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.test/businesses",
      expect.objectContaining({
        method: "POST",
        headers: {
          Authorization: "Bearer token",
          "Content-Type": "application/json"
        },
        body: payload,
        cache: "no-store"
      })
    );
  });

  it("does not create a business without authentication", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const response = await POST(
      new Request("https://web.test/api/businesses", {
        method: "POST",
        body: JSON.stringify({ name: "Bakery" })
      })
    );

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

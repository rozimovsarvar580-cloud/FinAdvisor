import { afterEach, describe, expect, it, vi } from "vitest";

import { DELETE, GET, PATCH, PUT } from "./route";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("saved plan edit proxy", () => {
  it("requires authentication to load a saved plan", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET(
      new Request("https://web.finadvisor.test/api/plans/plan-1"),
      { params: { planId: "plan-1" } }
    );

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("forwards an authenticated plan load to the matching plan", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ plan_id: "plan/one", version: 1 }, { status: 200 })
    );
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET(
      new Request("https://web.finadvisor.test/api/plans/plan%2Fone", {
        headers: { Authorization: "Bearer owner-token" }
      }),
      { params: { planId: "plan/one" } }
    );

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({ plan_id: "plan/one", version: 1 });
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/plans/plan%2Fone",
      expect.objectContaining({
        headers: { Authorization: "Bearer owner-token" },
        cache: "no-store"
      })
    );
  });

  it("requires authentication", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await PUT(
      new Request("https://web.finadvisor.test/api/plans/plan-1", {
        method: "PUT",
        body: "{}"
      }),
      { params: { planId: "plan-1" } }
    );

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("forwards an authenticated edit to the matching plan", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ plan_id: "plan/one", version: 2 }, { status: 200 })
    );
    vi.stubGlobal("fetch", fetchMock);
    const payload = JSON.stringify({
      summary: "Updated summary",
      sections: [{ title: "Operations", content: "Updated details." }]
    });

    const response = await PUT(
      new Request("https://web.finadvisor.test/api/plans/plan%2Fone", {
        method: "PUT",
        headers: {
          Authorization: "Bearer owner-token",
          "Content-Type": "application/json"
        },
        body: payload
      }),
      { params: { planId: "plan/one" } }
    );

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({ plan_id: "plan/one", version: 2 });
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/plans/plan%2Fone",
      expect.objectContaining({
        method: "PUT",
        headers: {
          Authorization: "Bearer owner-token",
          "Content-Type": "application/json"
        },
        body: payload,
        cache: "no-store"
      })
    );
  });

  it("forwards an authenticated plan rename", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ id: "plan/one", business_name: "New title" })
    );
    vi.stubGlobal("fetch", fetchMock);
    const body = JSON.stringify({ title: "New title" });

    const response = await PATCH(
      new Request("https://web.finadvisor.test/api/plans/plan%2Fone", {
        method: "PATCH",
        headers: { Authorization: "Bearer owner-token" },
        body
      }),
      { params: { planId: "plan/one" } }
    );

    expect(response.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/plans/plan%2Fone",
      expect.objectContaining({
        method: "PATCH",
        headers: {
          Authorization: "Bearer owner-token",
          "Content-Type": "application/json"
        },
        body
      })
    );
  });

  it("forwards an authenticated plan deletion", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const response = await DELETE(
      new Request("https://web.finadvisor.test/api/plans/plan-1", {
        method: "DELETE",
        headers: { Authorization: "Bearer owner-token" }
      }),
      { params: { planId: "plan-1" } }
    );

    expect(response.status).toBe(204);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/plans/plan-1",
      expect.objectContaining({
        method: "DELETE",
        headers: { Authorization: "Bearer owner-token" },
        cache: "no-store"
      })
    );
  });
});

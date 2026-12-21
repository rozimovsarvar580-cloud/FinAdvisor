import { afterEach, describe, expect, it, vi } from "vitest";

<<<<<<< HEAD
const { getServerSession } = vi.hoisted(() => ({
  getServerSession: vi.fn()
}));

=======
const { getServerSession } = vi.hoisted(() => ({ getServerSession: vi.fn() }));
>>>>>>> loop/work
vi.mock("next-auth/next", () => ({ getServerSession }));
vi.mock("@/lib/auth", () => ({ authOptions: {} }));

import { GET } from "./route";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  getServerSession.mockReset();
});

<<<<<<< HEAD
describe("admin revenue CSV proxy", () => {
  it("requires an admin session and forwards the token server-side", async () => {
    getServerSession.mockResolvedValue({
      accessToken: "admin-access-token",
      user: { role: "admin" }
    });
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response("section,metric\nsummary,active", {
        status: 200,
        headers: { "content-type": "text/csv" }
=======
describe("GET /api/admin/revenue/export", () => {
  it("forwards the admin token and streams the CSV download", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    getServerSession.mockResolvedValue({
      accessToken: "admin-token",
      user: { role: "admin" }
    });
    const fetchMock = vi.fn().mockResolvedValue(
      new Response("metric,value\nmrr,100", {
        status: 200,
        headers: {
          "Content-Type": "text/csv; charset=utf-8",
          "Content-Disposition": 'attachment; filename="revenue.csv"'
        }
>>>>>>> loop/work
      })
    );
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET();

<<<<<<< HEAD
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/admin/revenue/export",
      expect.objectContaining({
        headers: {
          Authorization: expect.stringMatching(/^Bearer admin-access-token$/)
        },
        cache: "no-store"
      })
    );
    expect(response.headers.get("content-disposition")).toBe(
      "attachment; filename=admin_revenue.csv"
    );
    expect(await response.text()).toContain("active");
  });

  it("rejects non-admin sessions without contacting the API", async () => {
    getServerSession.mockResolvedValue({
      accessToken: "owner-access-token",
      user: { role: "tadbirkor" }
    });
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET();

    expect(response.status).toBe(403);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects admin sessions without an access token", async () => {
    getServerSession.mockResolvedValue({ user: { role: "admin" } });

    const response = await GET();

    expect(response.status).toBe(401);
  });
=======
    expect(response.status).toBe(200);
    expect(response.headers.get("content-type")).toContain("text/csv");
    expect(response.headers.get("content-disposition")).toContain("revenue.csv");
    expect(await response.text()).toContain("mrr,100");
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/admin/revenue/export",
      expect.objectContaining({
        headers: { Authorization: "Bearer admin-token" },
        cache: "no-store"
      })
    );
  });

  it("blocks unauthenticated and non-admin users before proxying", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    getServerSession.mockResolvedValueOnce(null).mockResolvedValueOnce({
      accessToken: "owner-token",
      user: { role: "tadbirkor" }
    });

    expect((await GET()).status).toBe(401);
    expect((await GET()).status).toBe(403);
    expect(fetchMock).not.toHaveBeenCalled();
  });
>>>>>>> loop/work
});

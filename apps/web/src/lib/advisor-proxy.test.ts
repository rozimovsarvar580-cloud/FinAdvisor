import { afterEach, describe, expect, it, vi } from "vitest";

import { forwardAdvisorRequest } from "./advisor-proxy";

describe("advisor API proxy", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("requires a bearer token before forwarding", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await forwardAdvisorRequest(
      new Request("https://web.test/api/advisor/reports"),
      ["reports"],
      "/advisor"
    );

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("forwards the authorization, query and preserves binary exports", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test/");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(new Uint8Array([37, 80, 68, 70]), {
        status: 200,
        headers: {
          "Content-Type": "application/pdf",
          "Content-Disposition": 'inline; filename="advisor-report.pdf"'
        }
      })
    );
    vi.stubGlobal("fetch", fetchMock);

    const response = await forwardAdvisorRequest(
      new Request("https://web.test/api/advisor/reports/report-1/pdf?locale=uz", {
        headers: { Authorization: "Bearer token" }
      }),
      ["reports", "report-1", "pdf"],
      "/advisor"
    );

    expect(fetchMock.mock.calls[0][0]).toBe(
      "https://api.finadvisor.test/advisor/reports/report-1/pdf?locale=uz"
    );
    const requestInit = fetchMock.mock.calls[0][1] as RequestInit;
    expect(new Headers(requestInit.headers).get("Authorization")).toBe(
      "Bearer token"
    );
    expect(requestInit.cache).toBe("no-store");
    expect(response.headers.get("Content-Type")).toBe("application/pdf");
    expect(response.headers.get("Content-Disposition")).toContain("advisor-report.pdf");
    expect(Array.from(new Uint8Array(await response.arrayBuffer()))).toEqual([
      37, 80, 68, 70
    ]);
  });

  it("maps feedback service outages to the feedback error key", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));

    const response = await forwardAdvisorRequest(
      new Request("https://web.test/api/feedback/import", {
        method: "POST",
        headers: {
          Authorization: "Bearer token",
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ source_format: "text", content: "Review" })
      }),
      ["import"],
      "/feedback",
      "feedback"
    );

    expect(response.status).toBe(503);
    await expect(response.json()).resolves.toEqual({
      detail: "feedback.service_unavailable"
    });
  });
});

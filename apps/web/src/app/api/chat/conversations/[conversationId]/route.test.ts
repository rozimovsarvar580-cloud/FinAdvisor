import { afterEach, describe, expect, it, vi } from "vitest";

import { DELETE, GET, PATCH } from "./route";

const context = { params: { conversationId: "conversation-1" } };

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("chat conversation proxy", () => {
  it("loads a conversation with owner authorization", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ id: "conversation-1", messages: [] })
    );
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET(
      new Request("https://web.finadvisor.test/api/chat/conversations/conversation-1", {
        headers: { Authorization: "Bearer owner-token" }
      }),
      context
    );

    expect(response.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/chat/conversations/conversation-1",
      expect.objectContaining({
        headers: { Authorization: "Bearer owner-token" },
        cache: "no-store"
      })
    );
  });

  it("renames a conversation with the authorized request body", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    const fetchMock = vi.fn().mockResolvedValue(Response.json({ title: "New title" }));
    vi.stubGlobal("fetch", fetchMock);
    const body = JSON.stringify({ title: "New title" });

    const response = await PATCH(
      new Request("https://web.finadvisor.test/api/chat/conversations/conversation-1", {
        method: "PATCH",
        headers: { Authorization: "Bearer owner-token" },
        body
      }),
      context
    );

    expect(response.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/chat/conversations/conversation-1",
      expect.objectContaining({ method: "PATCH", body })
    );
  });

  it("deletes a conversation", async () => {
    vi.stubEnv("FINADVISOR_API_URL", "https://api.finadvisor.test");
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const response = await DELETE(
      new Request("https://web.finadvisor.test/api/chat/conversations/conversation-1", {
        method: "DELETE",
        headers: { Authorization: "Bearer owner-token" }
      }),
      context
    );

    expect(response.status).toBe(204);
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.finadvisor.test/chat/conversations/conversation-1",
      expect.objectContaining({ method: "DELETE" })
    );
  });
});

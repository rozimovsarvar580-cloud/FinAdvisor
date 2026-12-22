import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

const mocks = vi.hoisted(() => ({
  onOpenConversation: vi.fn(),
  onPlansChanged: vi.fn()
}));

vi.mock("next-auth/react", () => ({
  useSession: () => ({
    status: "authenticated",
    data: { accessToken: "history-token" }
  })
}));

vi.mock("@/components/workspace/workspace-context", () => ({
  useWorkspace: () => ({
    selectedBusinessId: "business-1",
    selectedBusiness: { id: "business-1", name: "Bakery" }
  })
}));

vi.mock("@/i18n/navigation", () => ({
  Link: ({
    children,
    href,
    ...props
  }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
    <a href={href} {...props}>
      {children}
    </a>
  )
}));

import { WorkspaceHistory } from "./history";

afterEach(() => {
  vi.unstubAllGlobals();
  mocks.onOpenConversation.mockReset();
  mocks.onPlansChanged.mockReset();
});

beforeEach(() => {
  mocks.onOpenConversation.mockReset();
  mocks.onPlansChanged.mockReset();
});

const conversation = {
  id: "conversation-1",
  business_id: "business-1",
  title: "Opening a bakery",
  created_at: "2026-02-01T10:00:00Z",
  updated_at: "2026-02-02T10:00:00Z"
};
const plan = {
  id: "plan-1",
  business_id: "business-1",
  business_name: "Bakery launch plan",
  location: "Tashkent",
  sector_id: "restaurant_cafe",
  created_at: "2026-02-03T10:00:00Z"
};

function renderHistory() {
  return render(
    <NextIntlClientProvider
      locale="en"
      messages={enMessages as unknown as AbstractIntlMessages}
    >
      <WorkspaceHistory
        activeConversationId={null}
        onOpenConversation={mocks.onOpenConversation}
        onPlansChanged={mocks.onPlansChanged}
      />
    </NextIntlClientProvider>
  );
}

describe("business history", () => {
  it("searches, opens, renames, and deletes business conversations and plans", async () => {
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url.startsWith("/api/chat/conversations?")) {
          return Response.json([conversation]);
        }
        if (url.startsWith("/api/plans/mine?")) {
          return Response.json({ items: [plan] });
        }
        if (url === "/api/chat/conversations/conversation-1" && method === "GET") {
          return Response.json({
            ...conversation,
            messages: [
              {
                role: "user",
                content: "How do I start?",
                created_at: "2026-02-01T10:00:00Z"
              },
              {
                role: "assistant",
                content: "Start with your costs.",
                created_at: "2026-02-01T10:01:00Z"
              }
            ]
          });
        }
        if (url === "/api/chat/conversations/conversation-1" && method === "PATCH") {
          return Response.json({ ...conversation, title: "Renamed conversation" });
        }
        if (url === "/api/plans/plan-1" && method === "PATCH") {
          return Response.json({ ...plan, business_name: "Renamed plan" });
        }
        if (method === "DELETE") return new Response(null, { status: 204 });
        throw new Error(`Unexpected history request: ${method} ${url}`);
      }
    );
    vi.stubGlobal("fetch", fetchMock);

    renderHistory();

    const search = await screen.findByRole("searchbox", {
      name: "Search conversations and plans"
    });
    expect(await screen.findByText("Opening a bakery")).toBeDefined();
    expect(screen.getByText("Bakery launch plan")).toBeDefined();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/chat/conversations?business_id=business-1",
      expect.objectContaining({
        headers: { Authorization: "Bearer history-token" },
        cache: "no-store"
      })
    );

    fireEvent.change(search, { target: { value: "launch" } });
    expect(screen.getByText("Bakery launch plan")).toBeDefined();
    expect(screen.queryByText("Opening a bakery")).toBeNull();
    fireEvent.change(search, { target: { value: "" } });

    const conversationList = screen.getByRole("heading", {
      name: "Conversations"
    }).parentElement;
    expect(conversationList).not.toBeNull();
    fireEvent.click(within(conversationList as HTMLElement).getByRole("button", { name: "Open" }));
    await waitFor(() =>
      expect(mocks.onOpenConversation).toHaveBeenCalledWith({
        id: "conversation-1",
        messages: [
          { role: "user", content: "How do I start?" },
          { role: "assistant", content: "Start with your costs." }
        ]
      })
    );

    fireEvent.click(screen.getAllByRole("button", { name: "Rename" })[0]);
    fireEvent.change(screen.getByRole("textbox", { name: "History item name" }), {
      target: { value: "Renamed conversation" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Save name" }));
    expect(await screen.findByText("Renamed conversation")).toBeDefined();

    const planList = screen.getByRole("heading", { name: "Plans" })
      .parentElement;
    expect(planList).not.toBeNull();
    fireEvent.click(
      within(planList as HTMLElement).getByRole("button", { name: "Rename" })
    );
    fireEvent.change(screen.getByRole("textbox", { name: "History item name" }), {
      target: { value: "Renamed plan" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Save name" }));
    expect(await screen.findByText("Renamed plan")).toBeDefined();
    expect(mocks.onPlansChanged).toHaveBeenCalledOnce();

    fireEvent.click(within(planList as HTMLElement).getByRole("button", { name: "Delete" }));
    await waitFor(() => expect(screen.queryByText("Renamed plan")).toBeNull());
  });
});

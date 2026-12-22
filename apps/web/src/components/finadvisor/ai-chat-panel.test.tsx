import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

import { AIChatPanel } from "./ai-chat-panel";

vi.mock("next-auth/react", () => ({
  useSession: () => ({ data: { accessToken: "chat-test-token" } })
}));

afterEach(() => {
  window.history.replaceState({}, "", "/");
  vi.unstubAllGlobals();
});

function responseForConversation(conversationId: string) {
  const body = [
    `event: metadata\ndata: ${JSON.stringify({
      conversation_id: conversationId,
      intent: "tax",
      sources: [
        {
          source: "Tax guide",
          source_url: "https://example.test/tax-guide"
        }
      ]
    })}\n\n`,
    'data: {"text":"Use the official guide."}\n\n'
  ].join("");
  const stream = new ReadableStream({
    start(controller) {
      controller.enqueue(new TextEncoder().encode(body));
      controller.close();
    }
  });
  return new Response(stream, {
    status: 200,
    headers: { "Content-Type": "text/event-stream" }
  });
}

function responseForToolConfirmation(conversationId: string) {
  const body = [
    `event: metadata\ndata: ${JSON.stringify({
      conversation_id: conversationId,
      intent: "general",
      sources: []
    })}\n\n`,
    `event: tool_confirmation_required\ndata: ${JSON.stringify({
      tool_name: "market_research"
    })}\n\n`,
    'data: {"text":"Please confirm before searching."}\n\n'
  ].join("");
  const stream = new ReadableStream({
    start(controller) {
      controller.enqueue(new TextEncoder().encode(body));
      controller.close();
    }
  });
  return new Response(stream, {
    status: 200,
    headers: { "Content-Type": "text/event-stream" }
  });
}

function responseForToolResult(
  conversationId: string,
  toolName = "export_accounting_summary",
  result: Record<string, unknown> = {
    ok: true,
    content_type: "text/csv",
    filename: "accounting-month.csv",
    content: "metric,value\nrevenue,100"
  }
) {
  const body = [
    `event: metadata\ndata: ${JSON.stringify({
      conversation_id: conversationId,
      intent: "general",
      sources: []
    })}\n\n`,
    `event: tool_result\ndata: ${JSON.stringify({
      tool_name: toolName,
      result
    })}\n\n`,
    'data: {"text":"I prepared the accounting export."}\n\n'
  ].join("");
  const stream = new ReadableStream({
    start(controller) {
      controller.enqueue(new TextEncoder().encode(body));
      controller.close();
    }
  });
  return new Response(stream, {
    status: 200,
    headers: { "Content-Type": "text/event-stream" }
  });
}

function renderChatPanel() {
  return render(
    <NextIntlClientProvider
      locale="en"
      messages={enMessages as unknown as AbstractIntlMessages}
    >
      <AIChatPanel />
    </NextIntlClientProvider>
  );
}

describe("AI chat panel", () => {
  it("prefills the composer with a dashboard follow-up prompt", () => {
    window.history.replaceState(
      {},
      "",
      `/?prompt=${encodeURIComponent("Help me fill the missing dashboard data.")}`
    );

    renderChatPanel();

    expect(
      (screen.getByRole("textbox", { name: "Your message" }) as HTMLTextAreaElement)
        .value
    ).toBe("Help me fill the missing dashboard data.");
  });

  it("opens a saved conversation and continues with its conversation ID", async () => {
    const conversationId = "7c35cb41-6bdc-4c92-82af-a0a453ab7e6d";
    const fetchMock = vi
      .fn()
      .mockResolvedValue(responseForConversation(conversationId));
    vi.stubGlobal("fetch", fetchMock);
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <AIChatPanel
          loadedConversation={{
            id: conversationId,
            messages: [
              { role: "user", content: "How do I price my product?" },
              { role: "assistant", content: "Start with your supported costs." }
            ]
          }}
        />
      </NextIntlClientProvider>
    );

    expect(await screen.findByText("Start with your supported costs.")).toBeDefined();
    const input = screen.getByRole("textbox", { name: "Your message" });
    fireEvent.change(input, { target: { value: "Can you explain?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledOnce());
    const request = fetchMock.mock.calls[0][1] as RequestInit;
    expect(JSON.parse(String(request.body))).toMatchObject({
      conversation_id: conversationId,
      message: "Can you explain?"
    });
  });

  it("shows citation links and reuses the returned conversation ID", async () => {
    const conversationId = "7c35cb41-6bdc-4c92-82af-a0a453ab7e6d";
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(responseForConversation(conversationId))
      .mockResolvedValueOnce(responseForConversation(conversationId));
    vi.stubGlobal("fetch", fetchMock);
    renderChatPanel();

    const input = screen.getByRole("textbox", { name: "Your message" });
    fireEvent.change(input, { target: { value: "How do taxes work?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    const citation = await screen.findByRole("link", { name: "Tax guide" });
    expect(citation.getAttribute("href")).toBe("https://example.test/tax-guide");
    expect(citation.getAttribute("rel")).toBe("noopener noreferrer");
    expect(screen.getByText("Use the official guide.")).toBeDefined();

    fireEvent.change(input, { target: { value: "Can you explain further?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));

    const secondRequest = JSON.parse(fetchMock.mock.calls[1][1].body as string);
    expect(secondRequest.conversation_id).toBe(conversationId);
    expect(fetchMock.mock.calls[0][1].headers).toEqual(
      expect.objectContaining({ Authorization: "Bearer chat-test-token" })
    );
  });

  it("copies a completed assistant response", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal(
      "navigator",
      Object.assign(Object.create(navigator), {
        clipboard: { writeText }
      })
    );
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        responseForConversation("7c35cb41-6bdc-4c92-82af-a0a453ab7e6d")
      )
    );
    renderChatPanel();

    fireEvent.change(screen.getByRole("textbox", { name: "Your message" }), {
      target: { value: "How do taxes work?" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    fireEvent.click(
      await screen.findByRole("button", { name: "Copy response" })
    );
    await waitFor(() =>
      expect(writeText).toHaveBeenCalledWith("Use the official guide.")
    );
    expect(
      await screen.findByRole("button", { name: "Response copied" })
    ).toBeDefined();
  });

  it("requires explicit approval before retrying an external tool", async () => {
    const conversationId = "7c35cb41-6bdc-4c92-82af-a0a453ab7e6d";
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(responseForToolConfirmation(conversationId))
      .mockResolvedValueOnce(responseForConversation(conversationId));
    vi.stubGlobal("fetch", fetchMock);
    renderChatPanel();

    fireEvent.change(screen.getByRole("textbox", { name: "Your message" }), {
      target: { value: "Find public market information." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText(/wants to search public information/)).toBeDefined();
    fireEvent.click(
      screen.getByRole("button", { name: "Approve and search" })
    );
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));

    const confirmationRequest = JSON.parse(
      fetchMock.mock.calls[1][1].body as string
    );
    expect(confirmationRequest.confirmed_tool_names).toEqual([
      "market_research"
    ]);
  });

  it("renders streamed CSV tool results in the assistant response", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          responseForToolResult("7c35cb41-6bdc-4c92-82af-a0a453ab7e6d")
        )
    );
    renderChatPanel();

    fireEvent.change(screen.getByRole("textbox", { name: "Your message" }), {
      target: { value: "Export this month's accounting summary." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    const download = await screen.findByRole("link", { name: "Download CSV" });
    expect(download.getAttribute("download")).toBe("accounting-month.csv");
    expect(screen.getByText("I prepared the accounting export.")).toBeDefined();
  });

  it("refreshes saved plans after the plan-generation tool succeeds", async () => {
    const onPlanSaved = vi.fn();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        responseForToolResult(
          "7c35cb41-6bdc-4c92-82af-a0a453ab7e6d",
          "generate_business_plan",
          { ok: true, plan_id: "plan-1" }
        )
      )
    );
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <AIChatPanel onPlanSaved={onPlanSaved} />
      </NextIntlClientProvider>
    );

    fireEvent.change(screen.getByRole("textbox", { name: "Your message" }), {
      target: { value: "Create a business plan." }
    });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => expect(onPlanSaved).toHaveBeenCalledOnce());
  });

  it("uses the plan-builder mode and its polished prompts", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        responseForConversation("7c35cb41-6bdc-4c92-82af-a0a453ab7e6d")
      );
    vi.stubGlobal("fetch", fetchMock);
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <AIChatPanel mode="plan-builder" />
      </NextIntlClientProvider>
    );

    expect(
      screen.getByRole("heading", {
        name: "Turn your idea into a practical business plan"
      })
    ).toBeDefined();
    expect(
      screen.getByRole("button", {
        name: "I want to open a neighborhood bakery"
      })
    ).toBeDefined();
    fireEvent.change(
      screen.getByRole("textbox", { name: "Your message" }),
      { target: { value: "I want to open a bakery." } }
    );
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const request = JSON.parse(fetchMock.mock.calls[0][1].body as string);
    expect(request.mode).toBe("plan_builder");
  });

  it("renders an AI-created schedule and persists completed days", async () => {
    const body = [
      'event: metadata\ndata: {"conversation_id":"7c35cb41-6bdc-4c92-82af-a0a453ab7e6d","intent":"general","sources":[]}\n\n',
      `data: ${JSON.stringify({
        text: JSON.stringify({
          title: "Neighborhood bakery",
          summary: "A practical launch plan.",
          schedule: [
            {
              day: 1,
              action: "Interview five local customers",
              why: "Validate demand",
              impact: "Focus the offer"
            }
          ],
          next_question: "Which customer group should you test first?"
        })
      })}\n\n`
    ].join("");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          new ReadableStream({
            start(controller) {
              controller.enqueue(new TextEncoder().encode(body));
              controller.close();
            }
          }),
          { status: 200, headers: { "Content-Type": "text/event-stream" } }
        )
      )
    );
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <AIChatPanel mode="plan-builder" />
      </NextIntlClientProvider>
    );

    fireEvent.change(
      screen.getByRole("textbox", { name: "Your message" }),
      { target: { value: "Create a 30-day plan." } }
    );
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("Neighborhood bakery")).toBeDefined();
    const dayToggle = screen.getByRole("button", {
      name: "Mark day 1 complete"
    });
    fireEvent.click(dayToggle);
    await waitFor(() =>
      expect(window.localStorage.getItem(
        "finadvisor.plan-tracker.Neighborhood bakery"
      )).toBe("[1]")
    );
  });

  it("runs an AI-selected calculation through the finance-engine API", async () => {
    const body = [
      'event: metadata\ndata: {"conversation_id":"7c35cb41-6bdc-4c92-82af-a0a453ab7e6d","intent":"general","sources":[]}\n\n',
      `data: ${JSON.stringify({
        text: JSON.stringify({
          title: "Revenue plan",
          summary: "The finance engine will calculate the requested scenario.",
          schedule: [],
          calculator: {
            type: "reverse-revenue",
            inputs: {
              target_profit: "100000",
              fixed_costs: "50000",
              variable_cost_ratio_percent: "20"
            }
          },
          next_question: ""
        })
      })}\n\n`
    ].join("");
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          new ReadableStream({
            start(controller) {
              controller.enqueue(new TextEncoder().encode(body));
              controller.close();
            }
          }),
          { status: 200, headers: { "Content-Type": "text/event-stream" } }
        )
      )
      .mockResolvedValueOnce(
        Response.json({
          calculation_type: "reverse-revenue",
          result: {
            required_revenue: "187500",
            contribution_margin_ratio: "0.8"
          }
        })
      );
    vi.stubGlobal("fetch", fetchMock);
    render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <AIChatPanel mode="plan-builder" />
      </NextIntlClientProvider>
    );

    fireEvent.change(
      screen.getByRole("textbox", { name: "Your message" }),
      { target: { value: "Calculate the required revenue." } }
    );
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByText("Finance-engine result")).toBeDefined();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/calc/reverse-revenue",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          target_profit: "100000",
          fixed_costs: "50000",
          variable_cost_ratio_percent: "20"
        })
      })
    );
  });
});

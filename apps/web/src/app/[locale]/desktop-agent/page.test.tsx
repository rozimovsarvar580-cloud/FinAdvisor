import { act, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { hydrateRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import type { AbstractIntlMessages } from "use-intl";
import { describe, expect, it, vi } from "vitest";

import en from "@/messages/en.json";
import DesktopAgentPage from "./page";

describe("desktop agent download page", () => {
  it("shows downloads, system requirements, installation steps, and the unsigned warning", () => {
    render(
      <NextIntlClientProvider locale="en" messages={en as unknown as AbstractIntlMessages}>
        <DesktopAgentPage />
      </NextIntlClientProvider>
    );

    expect(screen.getByRole("heading", { name: "System requirements" })).toBeTruthy();
    expect(screen.getByText("A 64-bit processor.")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Installation" })).toBeTruthy();
    expect(screen.getByText("Launch FinAdvisor Agent and sign in to your account.")).toBeTruthy();
    expect(screen.getByRole("note").textContent).toContain("installer is currently unsigned");
    expect(screen.getAllByRole("link").some((link) => link.getAttribute("href")?.includes("releases/latest/download"))).toBe(true);
  });

  it("hydrates with a stable unknown platform before detecting the browser", async () => {
    vi.stubGlobal("navigator", undefined);
    const markup = renderToString(
      <NextIntlClientProvider locale="en" messages={en as unknown as AbstractIntlMessages}>
        <DesktopAgentPage />
      </NextIntlClientProvider>
    );
    vi.unstubAllGlobals();

    const originalUserAgent = navigator.userAgent;
    Object.defineProperty(navigator, "userAgent", {
      configurable: true,
      value: "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    });
    const container = document.createElement("div");
    container.innerHTML = markup;
    document.body.append(container);
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
    let root: ReturnType<typeof hydrateRoot> | undefined;

    try {
      await act(async () => {
        root = hydrateRoot(
          container,
          <NextIntlClientProvider locale="en" messages={en as unknown as AbstractIntlMessages}>
            <DesktopAgentPage />
          </NextIntlClientProvider>
        );
      });

      expect(consoleError.mock.calls.flat().join(" ")).not.toMatch(
        /hydration failed|text content does not match|server-rendered html/i
      );
      expect(screen.getByText("Detected: WINDOWS")).toBeTruthy();
    } finally {
      if (root) await act(async () => root?.unmount());
      Object.defineProperty(navigator, "userAgent", {
        configurable: true,
        value: originalUserAgent
      });
      container.remove();
      consoleError.mockRestore();
    }
  });
});

import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import en from "@/messages/en.json";

import { PwaManager } from "./pwa-manager";

function renderManager() {
  return render(
    <NextIntlClientProvider
      locale="en"
      messages={{ common: { pwa: en.common.pwa } }}
    >
      <PwaManager />
    </NextIntlClientProvider>
  );
}

function installEvent(
  outcome: "accepted" | "dismissed" = "accepted"
): Event & {
  prompt: ReturnType<typeof vi.fn>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
} {
  const event = new Event("beforeinstallprompt", { cancelable: true }) as Event & {
    prompt: ReturnType<typeof vi.fn>;
    userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
  };
  event.prompt = vi.fn().mockResolvedValue(undefined);
  event.userChoice = Promise.resolve({ outcome, platform: "web" });
  return event;
}

describe("PWA manager", () => {
  beforeEach(() => {
    window.localStorage.clear();
    Object.defineProperty(navigator, "serviceWorker", {
      configurable: true,
      value: { register: vi.fn().mockResolvedValue({}) }
    });
    Object.defineProperty(navigator, "userAgent", {
      configurable: true,
      value: "Mozilla/5.0 Chrome"
    });
    Object.defineProperty(navigator, "platform", {
      configurable: true,
      value: "Win32"
    });
  });

  it("registers the service worker and prompts after browser install support", async () => {
    renderManager();
    const event = installEvent();
    act(() => {
      window.dispatchEvent(event);
    });

    expect(await screen.findByTestId("pwa-install-prompt")).toBeTruthy();
    const installButton = screen.getByRole("button", {
      name: en.common.pwa.installAction
    });
    fireEvent.click(installButton);
    await waitFor(() => expect(event.prompt).toHaveBeenCalledOnce());
    await waitFor(() => expect(screen.queryByTestId("pwa-install-prompt")).toBeNull());
    expect(navigator.serviceWorker.register).toHaveBeenCalledWith("/sw.js", {
      scope: "/"
    });
    expect(window.localStorage.getItem("finadvisor-pwa-install-dismissed")).toBe(
      "true"
    );
  });

  it("shows localized add-to-home-screen instructions on iOS", async () => {
    Object.defineProperty(navigator, "userAgent", {
      configurable: true,
      value: "Mozilla/5.0 (iPhone; CPU iPhone OS)"
    });
    renderManager();

    expect(await screen.findByText(en.common.pwa.iosInstructions)).toBeTruthy();
    fireEvent.click(
      screen.getByRole("button", { name: en.common.pwa.dismissAction })
    );
    expect(screen.queryByTestId("pwa-install-prompt")).toBeNull();
  });
});

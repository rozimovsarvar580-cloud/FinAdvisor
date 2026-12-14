"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
}

const DISMISSED_KEY = "finadvisor-pwa-install-dismissed";

function isIOSDevice(): boolean {
  return (
    /iphone|ipad|ipod/i.test(navigator.userAgent) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1)
  );
}

function isStandalone(): boolean {
  const navigatorWithStandalone = navigator as Navigator & {
    standalone?: boolean;
  };
  return (
    window.matchMedia?.("(display-mode: standalone)").matches === true ||
    navigatorWithStandalone.standalone === true
  );
}

function wasDismissed(): boolean {
  try {
    return window.localStorage.getItem(DISMISSED_KEY) === "true";
  } catch (error) {
    if (error instanceof DOMException) return false;
    throw error;
  }
}

function saveDismissed(): void {
  try {
    window.localStorage.setItem(DISMISSED_KEY, "true");
  } catch (error) {
    if (!(error instanceof DOMException)) throw error;
  }
}

export function PwaManager() {
  const t = useTranslations("common.pwa");
  const [installPrompt, setInstallPrompt] =
    useState<BeforeInstallPromptEvent | null>(null);
  const [isIOS, setIsIOS] = useState(false);
  const [hidden, setHidden] = useState(true);
  const [installing, setInstalling] = useState(false);
  const [installFailed, setInstallFailed] = useState(false);

  useEffect(() => {
    if ("serviceWorker" in navigator) {
      void navigator.serviceWorker
        .register("/sw.js", { scope: "/" })
        .catch((error: unknown) => {
          console.error("FinAdvisor service worker registration failed", error);
        });
    }

    setIsIOS(isIOSDevice());
    setHidden(isStandalone() || wasDismissed());

    const handleInstallPrompt = (event: Event) => {
      event.preventDefault();
      setInstallPrompt(event as BeforeInstallPromptEvent);
    };
    const handleInstalled = () => {
      saveDismissed();
      setHidden(true);
      setInstallPrompt(null);
    };
    window.addEventListener("beforeinstallprompt", handleInstallPrompt);
    window.addEventListener("appinstalled", handleInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", handleInstallPrompt);
      window.removeEventListener("appinstalled", handleInstalled);
    };
  }, []);

  const dismiss = () => {
    saveDismissed();
    setHidden(true);
  };

  const install = async () => {
    if (!installPrompt) return;
    setInstalling(true);
    setInstallFailed(false);
    try {
      await installPrompt.prompt();
      const choice = await installPrompt.userChoice;
      if (choice.outcome === "accepted") {
        saveDismissed();
        setHidden(true);
      }
      setInstallPrompt(null);
    } catch {
      setInstallFailed(true);
    } finally {
      setInstalling(false);
    }
  };

  if (hidden || (!installPrompt && !isIOS)) return null;

  return (
    <section
      aria-labelledby="pwa-install-title"
      className="fixed inset-x-4 bottom-4 z-50 mx-auto max-w-md rounded-2xl border border-border bg-card p-5 text-card-foreground shadow-xl sm:left-auto sm:right-6"
      data-testid="pwa-install-prompt"
      role="region"
    >
      <h2 className="text-base font-semibold" id="pwa-install-title">
        {t("installTitle")}
      </h2>
      <p className="mt-2 text-sm leading-6 text-muted-foreground">
        {t("installDescription")}
      </p>
      {isIOS ? (
        <p className="mt-2 text-sm leading-6 text-muted-foreground">
          {t("iosInstructions")}
        </p>
      ) : null}
      {installFailed ? (
        <p className="mt-2 text-sm text-destructive" role="alert">
          {t("installFailed")}
        </p>
      ) : null}
      <div className="mt-4 flex flex-wrap gap-3">
        {installPrompt ? (
          <Button
            disabled={installing}
            loading={installing}
            onClick={() => void install()}
          >
            {installing ? t("installing") : t("installAction")}
          </Button>
        ) : null}
        <Button onClick={dismiss} variant="outline">
          {t("dismissAction")}
        </Button>
      </div>
    </section>
  );
}

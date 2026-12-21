"use client";

import { z } from "zod";
import { useSession } from "next-auth/react";
import { useEffect, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";

const preferenceSchema = z.object({ opt_in: z.boolean() });
const telegramStatusSchema = z.object({
  enabled: z.boolean(),
  connected: z.boolean(),
  provider: z.enum(["email", "telegram", "disabled"])
});
const telegramLinkSchema = z.object({ url: z.string().url() });

export function WeeklyDigestSettings() {
  const t = useTranslations("weeklyDigest");
  const { data: session } = useSession();
  const [optIn, setOptIn] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(false);
  const [saved, setSaved] = useState(false);
  const [telegramEnabled, setTelegramEnabled] = useState(false);
  const [telegramConnected, setTelegramConnected] = useState(false);
  const [provider, setProvider] = useState<"email" | "telegram" | "disabled">("email");
  const [telegramBusy, setTelegramBusy] = useState(false);
  const [telegramLink, setTelegramLink] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadSettings() {
      try {
        const [preferenceResponse, telegramResponse] = await Promise.all([
          fetch("/api/weekly-digest/preferences", { cache: "no-store" }),
          fetch("/api/weekly-digest/telegram", { cache: "no-store" })
        ]);
        if (!preferenceResponse.ok || !telegramResponse.ok) {
          if (active) setError(true);
          return;
        }
        const [preference, telegram] = await Promise.all([
          preferenceResponse.json().then((value) => preferenceSchema.parse(value)),
          telegramResponse.json().then((value) => telegramStatusSchema.parse(value))
        ]);
        if (active) {
          setOptIn(preference.opt_in);
          setTelegramEnabled(telegram.enabled);
          setTelegramConnected(telegram.connected);
          setProvider(telegram.provider);
        }
      } catch (caught) {
        if (
          !(
            caught instanceof TypeError ||
            caught instanceof SyntaxError ||
            caught instanceof z.ZodError
          )
        ) {
          throw caught;
        }
        if (active) setError(true);
      } finally {
        if (active) setLoading(false);
      }
    }
    if (session?.user.role === "tadbirkor") {
      void loadSettings();
    } else {
      setLoading(false);
    }
    return () => {
      active = false;
    };
  }, [session?.user.role]);

  async function savePreference(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(false);
    setSaved(false);
    try {
      const response = await fetch("/api/weekly-digest/preferences", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ opt_in: optIn })
      });
      if (!response.ok) {
        setError(true);
        return;
      }
      const preference = preferenceSchema.parse(await response.json());
      setOptIn(preference.opt_in);
      setSaved(true);
    } catch (caught) {
      if (
        !(
          caught instanceof TypeError ||
          caught instanceof SyntaxError ||
          caught instanceof z.ZodError
        )
      ) {
        throw caught;
      }
      setError(true);
    } finally {
      setSaving(false);
    }
  }

  async function manageTelegram(method: "POST" | "DELETE") {
    setTelegramBusy(true);
    setError(false);
    setTelegramLink(null);
    try {
      const response = await fetch("/api/weekly-digest/telegram", {
        method
      });
      if (!response.ok) {
        setError(true);
        return;
      }
      if (method === "POST") {
        const link = telegramLinkSchema.parse(await response.json());
        setTelegramLink(link.url);
      } else {
        const status = telegramStatusSchema.parse(await response.json());
        setTelegramConnected(status.connected);
      }
    } catch (caught) {
      if (
        !(
          caught instanceof TypeError ||
          caught instanceof SyntaxError ||
          caught instanceof z.ZodError
        )
      ) {
        throw caught;
      }
      setError(true);
    } finally {
      setTelegramBusy(false);
    }
  }

  async function refreshTelegramStatus() {
    setTelegramBusy(true);
    setError(false);
    try {
      const response = await fetch("/api/weekly-digest/telegram", {
        cache: "no-store"
      });
      if (!response.ok) {
        setError(true);
        return;
      }
      const status = telegramStatusSchema.parse(await response.json());
      setTelegramConnected(status.connected);
      setTelegramLink(null);
    } catch (caught) {
      if (
        !(
          caught instanceof TypeError ||
          caught instanceof SyntaxError ||
          caught instanceof z.ZodError
        )
      ) {
        throw caught;
      }
      setError(true);
    } finally {
      setTelegramBusy(false);
    }
  }

  if (session?.user.role !== "tadbirkor") return null;

  return (
    <section className="rounded-2xl border border-border bg-card p-6">
      <h2 className="text-xl font-semibold">{t("settingsTitle")}</h2>
      <p className="mt-2 text-sm text-muted-foreground">
        {t("settingsDescription")}
      </p>
      <p className="mt-2 text-sm text-muted-foreground">
        {t("providerLabel", { channel: t(`provider.${provider}`) })}
      </p>
      {loading ? (
        <p className="mt-4 text-sm text-muted-foreground" role="status">
          {t("loading")}
        </p>
      ) : (
        <form className="mt-4 space-y-4" onSubmit={savePreference}>
          <label className="flex items-start gap-3 text-sm">
            <input
              checked={optIn}
              className="mt-0.5 h-4 w-4 rounded border-input accent-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
              disabled={saving}
              onChange={(event) => setOptIn(event.target.checked)}
              type="checkbox"
            />
            <span>{t("optInLabel")}</span>
          </label>
          {error ? (
            <p className="text-sm text-destructive" role="alert">
              {t("settingsFailed")}
            </p>
          ) : null}
          {saved ? (
            <p className="text-sm text-primary" role="status">
              {t("settingsSaved")}
            </p>
          ) : null}
          <button
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
            disabled={saving}
            type="submit"
          >
            {saving ? t("saving") : t("save")}
          </button>
        </form>
      )}
      <div className="mt-6 border-t border-border pt-5">
        <h3 className="font-medium">{t("telegramTitle")}</h3>
        <p className="mt-1 text-sm text-muted-foreground">
          {t("telegramDescription")}
        </p>
        {telegramConnected ? (
          <p className="mt-3 text-sm text-primary" role="status">
            {t("telegramConnected")}
          </p>
        ) : null}
        {!telegramEnabled ? (
          <p className="mt-3 text-sm text-muted-foreground">
            {t("telegramUnavailable")}
          </p>
        ) : null}
        {telegramLink ? (
          <p className="mt-3 text-sm">
            <a
              className="text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              href={telegramLink}
              rel="noopener noreferrer"
              target="_blank"
            >
              {t("telegramOpenLink")}
            </a>
          </p>
        ) : null}
        <div className="mt-3 flex flex-wrap gap-3">
          {telegramEnabled ? (
            <button
              className="rounded-md border border-border px-4 py-2 text-sm font-medium transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
              disabled={telegramBusy}
              onClick={() => void manageTelegram(telegramConnected ? "DELETE" : "POST")}
              type="button"
            >
              {telegramBusy
                ? t("telegramWorking")
                : telegramConnected
                  ? t("telegramUnlink")
                  : t("telegramLink")}
            </button>
          ) : null}
          <button
            className="rounded-md border border-border px-4 py-2 text-sm font-medium transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
            disabled={telegramBusy}
            onClick={() => void refreshTelegramStatus()}
            type="button"
          >
            {telegramBusy ? t("telegramWorking") : t("telegramRefresh")}
          </button>
        </div>
      </div>
    </section>
  );
}

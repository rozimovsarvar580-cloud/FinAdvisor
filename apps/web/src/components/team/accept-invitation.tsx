"use client";

import { useState } from "react";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";
import Link from "next/link";

const panelClass =
  "rounded-xl border border-border bg-card p-6 text-card-foreground shadow-sm";
const buttonClass =
  "rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50";

export function AcceptInvitation({
  locale,
  token
}: {
  locale: string;
  token: string | null;
}) {
  const t = useTranslations("teamInvites");
  const { data: session, status } = useSession();
  const [busy, setBusy] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [error, setError] = useState(false);
  const callbackUrl = `/${locale}/team/invitations/accept?token=${encodeURIComponent(token ?? "")}`;

  async function accept() {
    if (!session?.accessToken || !token) return;
    setBusy(true);
    setError(false);
    try {
      const response = await fetch("/api/team/invitations/accept", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${session.accessToken}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ token })
      });
      setAccepted(response.ok);
      setError(!response.ok);
    } catch (caught) {
      if (!(caught instanceof TypeError)) throw caught;
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-xl px-4 py-12">
      <section className={panelClass}>
        <h1 className="text-2xl font-semibold">{t("acceptTitle")}</h1>
        <p className="mt-2 text-sm text-muted-foreground">{t("acceptDescription")}</p>
        {!token ? (
          <p className="mt-5 text-sm text-destructive" role="alert">{t("missingToken")}</p>
        ) : accepted ? (
          <p className="mt-5 text-sm text-primary" role="status">{t("acceptedNotice")}</p>
        ) : status !== "authenticated" || !session ? (
          <>
            <p className="mt-5 text-sm text-muted-foreground">{t("acceptNotSignedIn")}</p>
            <div className="mt-4 flex flex-wrap gap-4">
              <Link className="text-primary underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" href={`/${locale}/login?callbackUrl=${encodeURIComponent(callbackUrl)}`}>
                {t("login")}
              </Link>
              <Link className="text-primary underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" href={`/${locale}/signup?callbackUrl=${encodeURIComponent(callbackUrl)}&role=buxgalter`}>
                {t("signup")}
              </Link>
            </div>
          </>
        ) : session.user.role !== "buxgalter" ? (
          <p className="mt-5 text-sm text-destructive" role="alert">{t("wrongRole")}</p>
        ) : (
          <>
            <button
              className={`${buttonClass} mt-5`}
              disabled={busy}
              onClick={() => void accept()}
              type="button"
            >
              {busy ? t("accepting") : t("accept")}
            </button>
            {error ? <p className="mt-4 text-sm text-destructive" role="alert">{t("acceptFailed")}</p> : null}
          </>
        )}
      </section>
    </main>
  );
}

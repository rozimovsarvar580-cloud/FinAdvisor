"use client";

import { z } from "zod";
import { useSession } from "next-auth/react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import Link from "next/link";

const invitationSchema = z.object({
  id: z.string(),
  email: z.string().email(),
  role: z.literal("buxgalter"),
  status: z.enum(["pending", "accepted", "revoked", "expired"]),
  created_at: z.string(),
  expires_at: z.string(),
  accepted_at: z.string().nullable()
});

const teamResponseSchema = z.object({
  items: z.array(invitationSchema),
  seat_limit: z.number().int().nonnegative(),
  used_seats: z.number().int().nonnegative()
});

type TeamResponse = z.infer<typeof teamResponseSchema>;
type TeamError = "loadFailed" | "actionFailed";

const panelClass =
  "rounded-xl border border-border bg-card p-5 text-card-foreground shadow-sm";
const inputClass =
  "w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50";
const buttonClass =
  "rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50";

export function TeamPanel({ locale }: { locale: string }) {
  const t = useTranslations("teamInvites");
  const { data: session, status } = useSession();
  const [team, setTeam] = useState<TeamResponse>();
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState<string>();
  const [error, setError] = useState<TeamError>();
  const [notice, setNotice] = useState<"invitationSent">();

  const loadTeam = useCallback(
    async (accessToken: string) => {
      setLoading(true);
      setError(undefined);
      try {
        const response = await fetch("/api/team/invitations", {
          headers: { Authorization: `Bearer ${accessToken}` },
          cache: "no-store"
        });
        if (!response.ok) {
          setError("loadFailed");
          return;
        }
        setTeam(teamResponseSchema.parse(await response.json()));
      } catch (caught) {
        if (!(caught instanceof TypeError)) throw caught;
        setError("loadFailed");
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    if (session?.accessToken && session.user.role === "tadbirkor") {
      void loadTeam(session.accessToken);
    }
  }, [loadTeam, session?.accessToken, session?.user.role]);

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session?.accessToken) return;
    setBusyId("invite");
    setError(undefined);
    setNotice(undefined);
    try {
      const response = await fetch("/api/team/invitations", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${session.accessToken}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ email })
      });
      if (!response.ok) {
        setError("actionFailed");
        return;
      }
      invitationSchema.parse(await response.json());
      setEmail("");
      setNotice("invitationSent");
      await loadTeam(session.accessToken);
    } catch (caught) {
      if (!(caught instanceof TypeError)) throw caught;
      setError("actionFailed");
    } finally {
      setBusyId(undefined);
    }
  }

  async function revoke(invitationId: string) {
    if (!session?.accessToken) return;
    setBusyId(invitationId);
    setError(undefined);
    setNotice(undefined);
    try {
      const response = await fetch(
        `/api/team/invitations/${encodeURIComponent(invitationId)}`,
        {
          method: "DELETE",
          headers: { Authorization: `Bearer ${session.accessToken}` }
        }
      );
      if (!response.ok) {
        setError("actionFailed");
        return;
      }
      await loadTeam(session.accessToken);
    } catch (caught) {
      if (!(caught instanceof TypeError)) throw caught;
      setError("actionFailed");
    } finally {
      setBusyId(undefined);
    }
  }

  if (status !== "authenticated" || !session) {
    return (
      <section className={panelClass}>
        <h1 className="text-2xl font-semibold">{t("title")}</h1>
        <p className="mt-2 text-sm text-muted-foreground">{t("loginRequired")}</p>
        <Link className="mt-4 inline-block text-primary underline" href={`/${locale}/login`}>
          {t("login")}
        </Link>
      </section>
    );
  }

  if (session.user.role !== "tadbirkor") {
    return (
      <section className={panelClass}>
        <h1 className="text-2xl font-semibold">{t("title")}</h1>
        <p className="mt-2 text-sm text-muted-foreground">{t("ownerOnly")}</p>
      </section>
    );
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">{t("title")}</h1>
        <p className="mt-2 text-sm text-muted-foreground">{t("subtitle")}</p>
      </header>

      <section className={panelClass}>
        <form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={invite}>
          <label className="flex-1 space-y-2 text-sm font-medium">
            {t("emailLabel")}
            <input
              autoComplete="email"
              className={inputClass}
              disabled={busyId !== undefined}
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </label>
          <button className={buttonClass} disabled={busyId !== undefined} type="submit">
            {busyId === "invite" ? t("inviting") : t("invite")}
          </button>
        </form>
        {notice ? <p className="mt-3 text-sm text-primary" role="status">{t(notice)}</p> : null}
        {error ? <p className="mt-3 text-sm text-destructive" role="alert">{t(error)}</p> : null}
      </section>

      <section aria-busy={loading} className={panelClass}>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-lg font-semibold">{t("listTitle")}</h2>
          {team ? (
            <p className="text-sm text-muted-foreground">
              {t("seatCount", { used: team.used_seats, limit: team.seat_limit })}
            </p>
          ) : null}
        </div>
        {loading && !team ? (
          <p className="mt-4 text-sm text-muted-foreground" role="status">{t("loading")}</p>
        ) : team?.items.length ? (
          <ul className="mt-4 divide-y divide-border">
            {team.items.map((invitation) => (
              <li
                className="flex flex-col justify-between gap-3 py-4 sm:flex-row sm:items-center"
                key={invitation.id}
              >
                <div>
                  <p className="font-medium">{invitation.email}</p>
                  <p className="text-sm text-muted-foreground">{t(invitation.status)}</p>
                </div>
                {invitation.status === "pending" || invitation.status === "accepted" ? (
                  <button
                    className={`${buttonClass} bg-destructive text-destructive-foreground hover:bg-destructive/90`}
                    disabled={busyId !== undefined}
                    onClick={() => void revoke(invitation.id)}
                    type="button"
                  >
                    {busyId === invitation.id ? t("revoking") : t("revoke")}
                  </button>
                ) : null}
              </li>
            ))}
          </ul>
        ) : !loading ? (
          <p className="mt-4 text-sm text-muted-foreground">{t("noInvitations")}</p>
        ) : null}
      </section>
    </div>
  );
}

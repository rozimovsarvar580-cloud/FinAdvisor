"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useSession } from "next-auth/react";
import { z } from "zod";

import {
  type LoadedChatConversation
} from "@/components/finadvisor/ai-chat-panel";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Link } from "@/i18n/navigation";
import { formatDateTime } from "@/lib/format";
import { useWorkspace } from "@/components/workspace/workspace-context";

const conversationSchema = z.object({
  id: z.string().min(1),
  business_id: z.string().nullable(),
  title: z.string(),
  created_at: z.string(),
  updated_at: z.string()
});
const conversationsSchema = z.array(conversationSchema);
const conversationDetailsSchema = conversationSchema.extend({
  messages: z.array(
    z.object({
      role: z.enum(["user", "assistant"]),
      content: z.string(),
      created_at: z.string()
    })
  )
});
const planSchema = z.object({
  id: z.string().min(1),
  business_id: z.string().nullable(),
  business_name: z.string(),
  location: z.string(),
  sector_id: z.string(),
  created_at: z.string()
});
const plansSchema = z.object({ items: z.array(planSchema) });

type Conversation = z.infer<typeof conversationSchema>;
type SavedPlan = z.infer<typeof planSchema>;
type HistoryKind = "conversation" | "plan";

class HistoryRequestError extends Error {}

export function WorkspaceHistory({
  activeConversationId,
  onOpenConversation,
  onPlansChanged
}: {
  activeConversationId: string | null;
  onOpenConversation: (conversation: LoadedChatConversation | null) => void;
  onPlansChanged?: () => void;
}) {
  const t = useTranslations("workspaceHistory");
  const locale = useLocale();
  const { data: session, status } = useSession();
  const { selectedBusinessId, selectedBusiness } = useWorkspace();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [plans, setPlans] = useState<SavedPlan[]>([]);
  const [search, setSearch] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [hasLoadError, setHasLoadError] = useState(false);
  const [actionError, setActionError] = useState(false);
  const [editing, setEditing] = useState<{ kind: HistoryKind; id: string }>();
  const [draftTitle, setDraftTitle] = useState("");
  const [pendingAction, setPendingAction] = useState<string>();
  const [retryCount, setRetryCount] = useState(0);
  const accessToken = session?.accessToken;

  useEffect(() => {
    let active = true;
    if (status === "loading") return () => { active = false; };
    const businessId = selectedBusinessId;
    if (!accessToken || !businessId) {
      setConversations([]);
      setPlans([]);
      setIsLoading(false);
      setHasLoadError(false);
      return () => { active = false; };
    }
    const query = `?business_id=${encodeURIComponent(businessId)}`;

    async function loadHistory() {
      setIsLoading(true);
      setHasLoadError(false);
      try {
        const [conversationResponse, planResponse] = await Promise.all([
          fetch(`/api/chat/conversations${query}`, {
            headers: { Authorization: `Bearer ${accessToken}` },
            cache: "no-store"
          }),
          fetch(`/api/plans/mine${query}`, {
            headers: { Authorization: `Bearer ${accessToken}` },
            cache: "no-store"
          })
        ]);
        if (!conversationResponse.ok || !planResponse.ok) {
          throw new HistoryRequestError("history_load_failed");
        }
        const [conversationPayload, planPayload] = await Promise.all([
          conversationResponse.json(),
          planResponse.json()
        ]);
        const parsedConversations = conversationsSchema.safeParse(conversationPayload);
        const parsedPlans = plansSchema.safeParse(planPayload);
        if (!parsedConversations.success) throw parsedConversations.error;
        if (!parsedPlans.success) throw parsedPlans.error;
        if (active) {
          setConversations(parsedConversations.data);
          setPlans(parsedPlans.data.items);
        }
      } catch (error) {
        if (
          error instanceof TypeError ||
          error instanceof SyntaxError ||
          error instanceof z.ZodError ||
          error instanceof HistoryRequestError
        ) {
          if (active) {
            setConversations([]);
            setPlans([]);
            setHasLoadError(true);
          }
        } else {
          throw error;
        }
      } finally {
        if (active) setIsLoading(false);
      }
    }

    void loadHistory();
    return () => { active = false; };
  }, [accessToken, retryCount, selectedBusinessId, status]);

  const searchTerm = search.trim().toLocaleLowerCase(locale);
  const visibleConversations = useMemo(
    () =>
      conversations.filter((item) =>
        item.title.toLocaleLowerCase(locale).includes(searchTerm)
      ),
    [conversations, locale, searchTerm]
  );
  const visiblePlans = useMemo(
    () =>
      plans.filter((item) =>
        `${item.business_name} ${item.location}`
          .toLocaleLowerCase(locale)
          .includes(searchTerm)
      ),
    [locale, plans, searchTerm]
  );

  async function openConversation(id: string) {
    if (!accessToken) return;
    setPendingAction(`open:${id}`);
    setActionError(false);
    try {
      const response = await fetch(
        `/api/chat/conversations/${encodeURIComponent(id)}`,
        {
          headers: { Authorization: `Bearer ${accessToken}` },
          cache: "no-store"
        }
      );
      if (!response.ok) throw new HistoryRequestError("conversation_load_failed");
      const parsed = conversationDetailsSchema.safeParse(await response.json());
      if (!parsed.success) throw parsed.error;
      onOpenConversation({
        id: parsed.data.id,
        messages: parsed.data.messages.map(({ role, content }) => ({
          role,
          content
        }))
      });
      document.getElementById("finadvisor-chat-input")?.focus();
    } catch (error) {
      if (
        error instanceof TypeError ||
        error instanceof SyntaxError ||
        error instanceof z.ZodError ||
        error instanceof HistoryRequestError
      ) {
        setActionError(true);
      } else {
        throw error;
      }
    } finally {
      setPendingAction(undefined);
    }
  }

  async function renameItem(
    event: FormEvent<HTMLFormElement>,
    kind: HistoryKind,
    id: string
  ) {
    event.preventDefault();
    if (!accessToken) return;
    const title = draftTitle.trim();
    if (!title) return;
    const actionKey = `rename:${kind}:${id}`;
    setPendingAction(actionKey);
    setActionError(false);
    try {
      const endpoint =
        kind === "conversation"
          ? `/api/chat/conversations/${encodeURIComponent(id)}`
          : `/api/plans/${encodeURIComponent(id)}`;
      const response = await fetch(endpoint, {
        method: "PATCH",
        headers: {
          Authorization: `Bearer ${accessToken}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ title }),
        cache: "no-store"
      });
      if (!response.ok) throw new HistoryRequestError("history_rename_failed");
      if (kind === "conversation") {
        const parsed = conversationSchema.safeParse(await response.json());
        if (!parsed.success) throw parsed.error;
        setConversations((items) =>
          items.map((item) => (item.id === id ? parsed.data : item))
        );
      } else {
        const parsed = planSchema.safeParse(await response.json());
        if (!parsed.success) throw parsed.error;
        setPlans((items) =>
          items.map((item) =>
            item.id === id
              ? { ...item, business_name: parsed.data.business_name }
              : item
          )
        );
        onPlansChanged?.();
      }
      setEditing(undefined);
      setDraftTitle("");
    } catch (error) {
      if (
        error instanceof TypeError ||
        error instanceof SyntaxError ||
        error instanceof z.ZodError ||
        error instanceof HistoryRequestError
      ) {
        setActionError(true);
      } else {
        throw error;
      }
    } finally {
      setPendingAction(undefined);
    }
  }

  async function deleteItem(kind: HistoryKind, id: string) {
    if (!accessToken) return;
    const actionKey = `delete:${kind}:${id}`;
    setPendingAction(actionKey);
    setActionError(false);
    try {
      const endpoint =
        kind === "conversation"
          ? `/api/chat/conversations/${encodeURIComponent(id)}`
          : `/api/plans/${encodeURIComponent(id)}`;
      const response = await fetch(endpoint, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${accessToken}` },
        cache: "no-store"
      });
      if (!response.ok) throw new HistoryRequestError("history_delete_failed");
      if (kind === "conversation") {
        setConversations((items) => items.filter((item) => item.id !== id));
        if (activeConversationId === id) onOpenConversation(null);
      } else {
        setPlans((items) => items.filter((item) => item.id !== id));
        onPlansChanged?.();
      }
    } catch (error) {
      if (
        error instanceof TypeError ||
        error instanceof z.ZodError ||
        error instanceof HistoryRequestError
      ) {
        setActionError(true);
      } else {
        throw error;
      }
    } finally {
      setPendingAction(undefined);
    }
  }

  function startRename(kind: HistoryKind, id: string, title: string) {
    setEditing({ kind, id });
    setDraftTitle(title);
    setActionError(false);
  }

  return (
    <section
      aria-labelledby="workspace-history-title"
      className="mt-8 scroll-mt-24 space-y-5"
      id="history"
    >
      <header>
        <h2 className="text-2xl font-semibold" id="workspace-history-title">
          {t("title")}
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {selectedBusiness ? t("description", { business: selectedBusiness.name }) : t("noBusiness")}
        </p>
      </header>
      {selectedBusinessId ? (
        <div className="max-w-xl">
          <label className="sr-only" htmlFor="history-search">{t("search")}</label>
          <Input
            id="history-search"
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t("search")}
            type="search"
            value={search}
          />
        </div>
      ) : null}
      {isLoading ? (
        <p className="py-5 text-sm text-muted-foreground" role="status">{t("loading")}</p>
      ) : hasLoadError ? (
        <div className="space-y-3" role="alert">
          <p className="text-sm text-destructive">{t("loadFailed")}</p>
          <Button
            onClick={() => setRetryCount((count) => count + 1)}
            type="button"
            variant="outline"
          >
            {t("retry")}
          </Button>
        </div>
      ) : !selectedBusinessId ? (
        <Card className="p-5 text-sm text-muted-foreground">{t("noBusiness")}</Card>
      ) : (
        <>
          <div className="flex justify-end">
            <Button
              onClick={() => onOpenConversation(null)}
              size="sm"
              type="button"
              variant="outline"
            >
              {t("newConversation")}
            </Button>
          </div>
          {actionError ? (
            <p className="text-sm text-destructive" role="alert">{t("actionFailed")}</p>
          ) : null}
          <div className="grid gap-5 lg:grid-cols-2">
            <HistoryList
              emptyText={searchTerm ? t("searchEmpty") : t("emptyConversations")}
              items={visibleConversations}
              kind="conversation"
              onDelete={(id) => void deleteItem("conversation", id)}
              onOpen={(id) => void openConversation(id)}
              onRename={startRename}
              onRenameSubmit={renameItem}
              editing={editing}
              draftTitle={draftTitle}
              onDraftTitleChange={setDraftTitle}
              onCancelRename={() => setEditing(undefined)}
              pendingAction={pendingAction}
              t={t}
              locale={locale}
            />
            <HistoryList
              emptyText={searchTerm ? t("searchEmpty") : t("emptyPlans")}
              items={visiblePlans}
              kind="plan"
              onDelete={(id) => void deleteItem("plan", id)}
              onOpen={() => undefined}
              onRename={startRename}
              onRenameSubmit={renameItem}
              editing={editing}
              draftTitle={draftTitle}
              onDraftTitleChange={setDraftTitle}
              onCancelRename={() => setEditing(undefined)}
              pendingAction={pendingAction}
              t={t}
              locale={locale}
            />
          </div>
        </>
      )}
    </section>
  );
}

function HistoryList({
  emptyText,
  items,
  kind,
  onDelete,
  onOpen,
  onRename,
  onRenameSubmit,
  editing,
  draftTitle,
  onDraftTitleChange,
  onCancelRename,
  pendingAction,
  t,
  locale
}: {
  emptyText: string;
  items: Array<Conversation | SavedPlan>;
  kind: HistoryKind;
  onDelete: (id: string) => void;
  onOpen: (id: string) => void;
  onRename: (kind: HistoryKind, id: string, title: string) => void;
  onRenameSubmit: (
    event: FormEvent<HTMLFormElement>,
    kind: HistoryKind,
    id: string
  ) => void;
  editing: { kind: HistoryKind; id: string } | undefined;
  draftTitle: string;
  onDraftTitleChange: (title: string) => void;
  onCancelRename: () => void;
  pendingAction: string | undefined;
  t: ReturnType<typeof useTranslations<"workspaceHistory">>;
  locale: string;
}) {
  const heading = kind === "conversation" ? t("conversations") : t("plans");
  return (
    <Card className="space-y-3 p-4 sm:p-5">
      <h3 className="font-semibold">{heading}</h3>
      {items.length ? (
        <ul className="space-y-3">
          {items.map((item) => {
            const title = "title" in item ? item.title : item.business_name;
            const itemDate =
              "updated_at" in item ? item.updated_at : item.created_at;
            const location = "location" in item ? `${item.location} · ` : "";
            const isEditing = editing?.kind === kind && editing.id === item.id;
            const isBusy =
              pendingAction?.endsWith(`:${item.id}`) ?? false;
            return (
              <li
                className="rounded-xl border border-border/70 bg-background/70 p-3"
                key={item.id}
              >
                {isEditing ? (
                  <form
                    className="space-y-3"
                    onSubmit={(event) => onRenameSubmit(event, kind, item.id)}
                  >
                    <label className="sr-only" htmlFor={`rename-${kind}-${item.id}`}>
                      {t("renameLabel")}
                    </label>
                    <Input
                      id={`rename-${kind}-${item.id}`}
                      maxLength={200}
                      onChange={(event) => onDraftTitleChange(event.target.value)}
                      required
                      value={draftTitle}
                    />
                    <div className="flex flex-wrap gap-2">
                      <Button disabled={isBusy || !draftTitle.trim()} size="sm" type="submit">
                        {t("save")}
                      </Button>
                      <Button
                        disabled={isBusy}
                        onClick={onCancelRename}
                        size="sm"
                        type="button"
                        variant="outline"
                      >
                        {t("cancel")}
                      </Button>
                    </div>
                  </form>
                ) : (
                  <>
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="break-words font-medium">{title}</p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          {location}
                          {formatDateTime(itemDate, locale)}
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {kind === "conversation" ? (
                          <Button
                            disabled={isBusy}
                            onClick={() => onOpen(item.id)}
                            size="sm"
                            type="button"
                            variant="outline"
                          >
                            {t("open")}
                          </Button>
                        ) : (
                          <Button asChild size="sm" variant="outline">
                            <Link href={`/plans/${encodeURIComponent(item.id)}`}>
                              {t("open")}
                            </Link>
                          </Button>
                        )}
                        <Button
                          disabled={isBusy}
                          onClick={() =>
                            onRename(kind, item.id, title)
                          }
                          size="sm"
                          type="button"
                          variant="outline"
                        >
                          {t("rename")}
                        </Button>
                        <Button
                          disabled={isBusy}
                          onClick={() => onDelete(item.id)}
                          size="sm"
                          type="button"
                          variant="destructive"
                        >
                          {isBusy ? t("working") : t("delete")}
                        </Button>
                      </div>
                    </div>
                  </>
                )}
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="py-3 text-sm text-muted-foreground">{emptyText}</p>
      )}
    </Card>
  );
}

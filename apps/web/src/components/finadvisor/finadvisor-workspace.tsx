"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import {
  type LoadedChatConversation
} from "@/components/finadvisor/ai-chat-panel";
import { SavedPlans } from "@/components/finadvisor/saved-plans";
import { AIHome } from "@/components/workspace/ai-home";
import { WorkspaceHistory } from "@/components/workspace/history";
import { useWorkspace } from "@/components/workspace/workspace-context";

export function FinAdvisorWorkspace() {
  const common = useTranslations("common");
  const { selectedBusinessId } = useWorkspace();
  const [plansVersion, setPlansVersion] = useState(0);
  const [openedConversation, setOpenedConversation] =
    useState<LoadedChatConversation | null>(null);

  useEffect(() => {
    setOpenedConversation(null);
  }, [selectedBusinessId]);

  function focusAIComposer() {
    document.getElementById("finadvisor-chat-input")?.focus();
  }

  function refreshSavedPlans() {
    setPlansVersion((version) => version + 1);
  }

  return (
    <main className="mx-auto min-h-[calc(100vh-4rem)] w-full max-w-[90rem] px-4 py-6 sm:px-7 sm:py-9">
      <AIHome
        key={openedConversation?.id ?? "new-conversation"}
        loadedConversation={openedConversation}
        onPlanSaved={refreshSavedPlans}
      />
      <SavedPlans
        embedded
        key={plansVersion}
        onCreatePlan={focusAIComposer}
      />
      <WorkspaceHistory
        activeConversationId={openedConversation?.id ?? null}
        onOpenConversation={setOpenedConversation}
        onPlansChanged={refreshSavedPlans}
      />
      <p className="mt-8 border-t border-border/70 pt-5 text-xs leading-5 text-muted-foreground">
        {common("disclaimer")}
      </p>
    </main>
  );
}

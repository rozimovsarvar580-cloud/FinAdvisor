"use client";

import { useTranslations } from "next-intl";

import {
  AIChatPanel,
  type LoadedChatConversation
} from "@/components/finadvisor/ai-chat-panel";
import { Card } from "@/components/ui/card";
import { Icon } from "@/components/ui/icon";
import { useWorkspace } from "@/components/workspace/workspace-context";

export function AIHome({
  onPlanSaved,
  loadedConversation
}: {
  onPlanSaved?: () => void;
  loadedConversation?: LoadedChatConversation | null;
}) {
  const t = useTranslations("finadvisor.chat.home");
  const {
    selectedBusiness,
    isLoadingBusinesses,
    aiStatus,
    isLoadingAIStatus,
    aiStatusFailed
  } = useWorkspace();

  const businessName =
    selectedBusiness?.name ??
    (isLoadingBusinesses ? t("businessLoading") : t("noBusiness"));
  const businessStage = selectedBusiness
    ? t(`stages.${selectedBusiness.stage}`)
    : t("notAvailable");
  const aiConnection = isLoadingAIStatus
    ? t("statusLoading")
    : aiStatusFailed
      ? t("statusUnavailable")
      : aiStatus?.connected
        ? t("statusConnected")
        : aiStatus
          ? t("statusDisconnected")
          : t("notAvailable");

  return (
    <>
      <AIChatPanel
        loadedConversation={loadedConversation}
        mode="home"
        onPlanSaved={onPlanSaved}
      />
      <section
        aria-labelledby="ai-home-summary-title"
        className="mt-6"
      >
        <h2
          className="mb-3 text-lg font-semibold tracking-tight"
          id="ai-home-summary-title"
        >
          {t("summaryTitle")}
        </h2>
        <div className="grid gap-3 md:grid-cols-3">
          <Card className="flex items-start gap-4 border-border/70 bg-card/80 p-5">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
              <Icon className="size-5" name="briefcase" />
            </span>
            <div className="min-w-0">
              <p className="text-sm text-muted-foreground">
                {t("businessCard")}
              </p>
              <p className="mt-1 truncate font-semibold" title={businessName}>
                {businessName}
              </p>
            </div>
          </Card>
          <Card className="flex items-start gap-4 border-border/70 bg-card/80 p-5">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
              <Icon className="size-5" name="chart" />
            </span>
            <div className="min-w-0">
              <p className="text-sm text-muted-foreground">
                {t("stageCard")}
              </p>
              <p className="mt-1 font-semibold">{businessStage}</p>
            </div>
          </Card>
          <Card className="flex items-start gap-4 border-border/70 bg-card/80 p-5">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
              <Icon className="size-5" name="sparkles" />
            </span>
            <div className="min-w-0">
              <p className="text-sm text-muted-foreground">
                {t("connectionCard")}
              </p>
              <p className="mt-1 font-semibold">{aiConnection}</p>
            </div>
          </Card>
        </div>
      </section>
    </>
  );
}

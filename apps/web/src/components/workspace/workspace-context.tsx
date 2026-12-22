"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode
} from "react";
import { usePathname } from "next/navigation";
import { useSession } from "next-auth/react";
import { z } from "zod";

const businessSchema = z.object({
  id: z.string().min(1),
  name: z.string(),
  sector_id: z.string(),
  stage: z.enum(["idea", "running"]),
  location: z.string(),
  currency: z.string(),
  archived_at: z.string().nullable().optional()
});

const aiStatusSchema = z.object({
  connected: z.boolean(),
  provider: z.string(),
  model: z.string()
});

export type WorkspaceBusiness = z.infer<typeof businessSchema>;
export type WorkspaceAIStatus = z.infer<typeof aiStatusSchema>;

type WorkspaceContextValue = {
  businesses: WorkspaceBusiness[];
  selectedBusinessId: string | null;
  selectedBusiness: WorkspaceBusiness | null;
  selectBusiness: (businessId: string) => void;
  refreshBusinesses: (preferredBusinessId?: string) => void;
  isLoadingBusinesses: boolean;
  businessLoadFailed: boolean;
  aiStatus: WorkspaceAIStatus | null;
  isLoadingAIStatus: boolean;
  aiStatusFailed: boolean;
};

const defaultContext: WorkspaceContextValue = {
  businesses: [],
  selectedBusinessId: null,
  selectedBusiness: null,
  selectBusiness: () => undefined,
  refreshBusinesses: () => undefined,
  isLoadingBusinesses: false,
  businessLoadFailed: false,
  aiStatus: null,
  isLoadingAIStatus: false,
  aiStatusFailed: false
};

const WorkspaceContext = createContext<WorkspaceContextValue>(defaultContext);
const STORAGE_KEY_PREFIX = "finadvisor.workspace.selected-business.v1";

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { data: session, status: sessionStatus } = useSession();
  const accessToken = session?.accessToken;
  const userId = session?.user?.id;
  const userRole = session?.user?.role;
  const isWorkspaceRoute =
    pathname?.split("/").some((segment) =>
      ["app", "dashboard", "desktop-agent"].includes(segment)
    ) ?? false;
  const [businesses, setBusinesses] = useState<WorkspaceBusiness[]>([]);
  const [selectedBusinessId, setSelectedBusinessId] = useState<string | null>(
    null
  );
  const [isLoadingBusinesses, setIsLoadingBusinesses] = useState(false);
  const [businessLoadFailed, setBusinessLoadFailed] = useState(false);
  const [aiStatus, setAIStatus] = useState<WorkspaceAIStatus | null>(null);
  const [isLoadingAIStatus, setIsLoadingAIStatus] = useState(false);
  const [aiStatusFailed, setAIStatusFailed] = useState(false);

  const businessLoadController = useRef<AbortController | null>(null);
  const loadBusinesses = useCallback((preferredBusinessId?: string) => {
    businessLoadController.current?.abort();
    if (
      !isWorkspaceRoute ||
      sessionStatus !== "authenticated" ||
      !accessToken ||
      userRole !== "tadbirkor"
    ) {
      setBusinesses([]);
      setSelectedBusinessId(null);
      setIsLoadingBusinesses(false);
      setBusinessLoadFailed(false);
      return undefined;
    }

    const controller = new AbortController();
    businessLoadController.current = controller;
    setIsLoadingBusinesses(true);
    setBusinessLoadFailed(false);
    void fetch("/api/businesses", {
      headers: { Authorization: `Bearer ${accessToken}` },
      cache: "no-store",
      signal: controller.signal
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("businesses_load_failed");
        const parsed = z.array(businessSchema).safeParse(await response.json());
        if (!parsed.success) throw new Error("businesses_response_invalid");
        setBusinesses(parsed.data);
        const storageKey = `${STORAGE_KEY_PREFIX}.${userId ?? "current"}`;
        let storedBusinessId: string | null = null;
        try {
          storedBusinessId = window.localStorage.getItem(storageKey);
        } catch {
          storedBusinessId = null;
        }
        const activeBusinesses = parsed.data.filter(
          (business) => !business.archived_at
        );
        const nextId =
          activeBusinesses.find(
            (business) => business.id === preferredBusinessId
          )?.id ??
          activeBusinesses.find((business) => business.id === storedBusinessId)
            ?.id ??
          activeBusinesses[0]?.id ??
          null;
        setSelectedBusinessId(nextId);
        try {
          if (nextId) window.localStorage.setItem(storageKey, nextId);
          else window.localStorage.removeItem(storageKey);
        } catch {
          setBusinessLoadFailed(true);
        }
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setBusinessLoadFailed(true);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoadingBusinesses(false);
          if (businessLoadController.current === controller) {
            businessLoadController.current = null;
          }
        }
      });

    return () => controller.abort();
  }, [accessToken, isWorkspaceRoute, sessionStatus, userId, userRole]);

  const refreshBusinesses = useCallback(
    (preferredBusinessId?: string) => {
      void loadBusinesses(preferredBusinessId);
    },
    [loadBusinesses]
  );

  useEffect(() => loadBusinesses(), [loadBusinesses]);

  useEffect(() => {
    if (!isWorkspaceRoute || sessionStatus !== "authenticated" || !accessToken) {
      setAIStatus(null);
      setAIStatusFailed(false);
      setIsLoadingAIStatus(false);
      return;
    }
    const controller = new AbortController();
    setIsLoadingAIStatus(true);
    setAIStatusFailed(false);
    void fetch("/api/ai/status", {
      headers: { Authorization: `Bearer ${accessToken}` },
      cache: "no-store",
      signal: controller.signal
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("ai_status_load_failed");
        const parsed = aiStatusSchema.safeParse(await response.json());
        if (!parsed.success) throw new Error("ai_status_response_invalid");
        setAIStatus(parsed.data);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setAIStatusFailed(true);
      })
      .finally(() => {
        if (!controller.signal.aborted) setIsLoadingAIStatus(false);
      });
    return () => controller.abort();
  }, [accessToken, isWorkspaceRoute, sessionStatus]);

  const selectBusiness = useCallback(
    (businessId: string) => {
      if (!businesses.some((business) => business.id === businessId)) return;
      setSelectedBusinessId(businessId);
      try {
        window.localStorage.setItem(
          `${STORAGE_KEY_PREFIX}.${userId ?? "current"}`,
          businessId
        );
      } catch {
        setBusinessLoadFailed(true);
      }
    },
    [businesses, userId]
  );

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      businesses,
      selectedBusinessId,
      selectedBusiness:
        businesses.find(
          (business) => business.id === selectedBusinessId
        ) ?? null,
      selectBusiness,
      refreshBusinesses,
      isLoadingBusinesses,
      businessLoadFailed,
      aiStatus,
      isLoadingAIStatus,
      aiStatusFailed
    }),
    [
      aiStatus,
      aiStatusFailed,
      businessLoadFailed,
      businesses,
      isLoadingAIStatus,
      isLoadingBusinesses,
      refreshBusinesses,
      selectBusiness,
      selectedBusinessId
    ]
  );

  return (
    <WorkspaceContext.Provider value={value}>
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  return useContext(WorkspaceContext);
}

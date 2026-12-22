"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useSession } from "next-auth/react";
import { z } from "zod";

import { Link, useRouter } from "@/i18n/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const businessesSchema = z.array(
  z.object({
    id: z.string().min(1),
    archived_at: z.string().nullable().optional()
  })
);
const sectorsSchema = z.array(
  z.object({
    id: z.string().min(1),
    names: z.record(z.string())
  })
);
const createdBusinessSchema = z.object({ id: z.string().min(1) });

type Sector = z.infer<typeof sectorsSchema>[number];
type BusinessDraft = {
  key: number;
  name: string;
  sectorId: string;
  stage: "idea" | "running";
  description: string;
  search: string;
};

function createBusinessDraft(key: number): BusinessDraft {
  return {
    key,
    name: "",
    sectorId: "",
    stage: "idea",
    description: "",
    search: ""
  };
}

export function BusinessOnboarding({
  mode = "onboarding",
  onBusinessesCreated,
  onCancel
}: {
  mode?: "onboarding" | "dialog";
  onBusinessesCreated?: (businessIds: string[]) => void;
  onCancel?: () => void;
}) {
  const locale = useLocale();
  const t = useTranslations("businessOnboarding");
  const { replace } = useRouter();
  const { data: session, status } = useSession();
  const accessToken = session?.accessToken;
  const role = session?.user.role;
  const isDialog = mode === "dialog";
  const [sectors, setSectors] = useState<Sector[]>([]);
  const [loadState, setLoadState] = useState<"loading" | "ready" | "error">(
    "loading"
  );
  const [isSaving, setIsSaving] = useState(false);
  const [saveFailed, setSaveFailed] = useState(false);
  const [businessLimitReached, setBusinessLimitReached] = useState(false);
  const [businesses, setBusinesses] = useState([createBusinessDraft(1)]);
  const [savedBusinessKeys, setSavedBusinessKeys] = useState<number[]>([]);
  const nextKey = useRef(2);
  const [loadAttempt, setLoadAttempt] = useState(0);

  useEffect(() => {
    if (status === "loading") return;
    if (status !== "authenticated" || role !== "tadbirkor") {
      replace("/app");
      return;
    }
    if (!accessToken) {
      setLoadState("error");
      return;
    }

    const controller = new AbortController();
    setLoadState("loading");
    setSaveFailed(false);
    setBusinessLimitReached(false);
    void (async () => {
      try {
        if (!isDialog) {
          const businessResponse = await fetch("/api/businesses", {
            headers: { Authorization: `Bearer ${accessToken}` },
            cache: "no-store",
            signal: controller.signal
          });
          if (!businessResponse.ok) {
            throw new Error("businesses_load_failed");
          }
          const parsedBusinesses = businessesSchema.safeParse(
            await businessResponse.json()
          );
          if (!parsedBusinesses.success) {
            throw new Error("businesses_response_invalid");
          }
          if (
            parsedBusinesses.data.some((business) => !business.archived_at)
          ) {
            replace("/app/finadvisor");
            return;
          }
        }

        const sectorsResponse = await fetch("/api/sectors", {
          cache: "no-store",
          signal: controller.signal
        });
        if (!sectorsResponse.ok) throw new Error("sectors_load_failed");
        const parsedSectors = sectorsSchema.safeParse(
          await sectorsResponse.json()
        );
        if (!parsedSectors.success) throw new Error("sectors_response_invalid");
        setSectors(parsedSectors.data);
        setLoadState("ready");
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setLoadState("error");
      }
    })();
    return () => controller.abort();
  }, [accessToken, isDialog, loadAttempt, replace, role, status]);

  function updateBusiness(key: number, patch: Partial<BusinessDraft>) {
    setBusinesses((current) =>
      current.map((business) =>
        business.key === key ? { ...business, ...patch } : business
      )
    );
  }

  function addBusiness() {
    setBusinesses((current) => [...current, createBusinessDraft(nextKey.current++)]);
  }

  function removeBusiness(key: number) {
    setBusinesses((current) =>
      current.length > 1
        ? current.filter((business) => business.key !== key)
        : current
    );
  }

  async function submitBusinesses(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!accessToken || isSaving) return;
    setSaveFailed(false);
    setBusinessLimitReached(false);
    setIsSaving(true);
    try {
      const createdBusinessIds: string[] = [];
      for (const business of businesses) {
        if (savedBusinessKeys.includes(business.key)) continue;
        const response = await fetch("/api/businesses", {
          method: "POST",
          headers: {
            Authorization: `Bearer ${accessToken}`,
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            name: business.name,
            sector_id: business.sectorId,
            stage: business.stage,
            short_description: business.description.trim() || null
          })
        });
        if (!response.ok) {
          setSaveFailed(true);
          setBusinessLimitReached(response.status === 429);
          return;
        }
        const createdBusiness = createdBusinessSchema.safeParse(
          await response.json()
        );
        if (!createdBusiness.success) {
          setSaveFailed(true);
          return;
        }
        createdBusinessIds.push(createdBusiness.data.id);
        setSavedBusinessKeys((current) => [...current, business.key]);
      }
      if (isDialog) {
        onBusinessesCreated?.(createdBusinessIds);
      } else {
        replace("/app/finadvisor");
      }
    } catch (error) {
      if (error instanceof TypeError) {
        setSaveFailed(true);
        return;
      }
      throw error;
    } finally {
      setIsSaving(false);
    }
  }

  if (status === "loading" || loadState === "loading") {
    return (
      isDialog ? (
        <div className="fixed inset-0 z-[70] flex items-center justify-center bg-background/70 p-4 backdrop-blur-sm">
          <div
            aria-label={t("addDialogTitle")}
            aria-modal="true"
            className="w-full max-w-3xl rounded-2xl border border-border bg-card p-6 shadow-2xl sm:p-8"
            role="dialog"
          >
            <p className="text-sm text-muted-foreground" role="status">
              {t("loading")}
            </p>
          </div>
        </div>
      ) : (
        <main className="mx-auto flex min-h-[70vh] max-w-3xl items-center px-4 py-12">
          <p className="text-sm text-muted-foreground" role="status">
            {t("loading")}
          </p>
        </main>
      )
    );
  }

  if (loadState === "error") {
    return (
      isDialog ? (
        <div className="fixed inset-0 z-[70] flex items-center justify-center bg-background/70 p-4 backdrop-blur-sm">
          <section
            aria-label={t("addDialogTitle")}
            aria-modal="true"
            className="w-full max-w-3xl rounded-2xl border border-border bg-card p-6 shadow-2xl"
            role="dialog"
          >
            <p className="text-sm text-destructive" role="alert">
              {t("loadFailed")}
            </p>
            <div className="mt-5 flex gap-3">
              <Button
                disabled={status !== "authenticated"}
                onClick={() => setLoadAttempt((current) => current + 1)}
                type="button"
                variant="outline"
              >
                {t("retry")}
              </Button>
              <Button onClick={onCancel} type="button" variant="ghost">
                {t("cancel")}
              </Button>
            </div>
          </section>
        </div>
      ) : (
        <main className="mx-auto flex min-h-[70vh] max-w-3xl items-center px-4 py-12">
          <section className="w-full rounded-2xl border border-border bg-card p-6 shadow-sm sm:p-8">
            <p className="text-sm text-destructive" role="alert">
              {t("loadFailed")}
            </p>
            <Button
              className="mt-5"
              disabled={status !== "authenticated"}
              onClick={() => setLoadAttempt((current) => current + 1)}
              type="button"
              variant="outline"
            >
              {t("retry")}
            </Button>
          </section>
        </main>
      )
    );
  }

  return (
    <main
      className={
        isDialog
          ? "fixed inset-0 z-[70] flex items-center justify-center bg-background/70 p-4 backdrop-blur-sm"
          : "mx-auto w-full max-w-3xl px-4 py-10 sm:py-16"
      }
      onClick={isDialog ? onCancel : undefined}
    >
      <section
        aria-label={isDialog ? t("addDialogTitle") : undefined}
        aria-modal={isDialog ? "true" : undefined}
        className={`w-full rounded-2xl border border-border bg-card p-6 shadow-sm sm:p-8 ${
          isDialog ? "max-h-[90vh] max-w-3xl overflow-y-auto shadow-2xl" : ""
        }`}
        onClick={(event) => event.stopPropagation()}
        role={isDialog ? "dialog" : undefined}
      >
        <header className="mb-8">
          <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            {t(isDialog ? "addDialogTitle" : "title")}
          </h1>
          <p className="mt-3 text-sm text-muted-foreground sm:text-base">
            {t(isDialog ? "addDialogDescription" : "description")}
          </p>
          {isDialog ? (
            <Button
              className="mt-4"
              onClick={onCancel}
              type="button"
              variant="outline"
            >
              {t("cancel")}
            </Button>
          ) : null}
        </header>
        <form className="space-y-6" onSubmit={submitBusinesses}>
          {businesses.map((business, index) => {
            const query = business.search.trim().toLocaleLowerCase(locale);
            const visibleSectors = sectors.filter(
              (sector) =>
                sector.id !== "generic_other" &&
                sector.names[locale]?.toLocaleLowerCase(locale).includes(query)
            );
            const otherSector = sectors.find(
              (sector) => sector.id === "generic_other"
            );
            const cardSectors = otherSector
              ? [...visibleSectors, otherSector]
              : visibleSectors;

            return (
              <fieldset
                className="space-y-5 rounded-xl border border-border p-4 sm:p-5"
                disabled={isSaving}
                key={business.key}
              >
                <legend className="px-2 text-base font-semibold text-foreground">
                  {t("businessNumber", { number: index + 1 })}
                </legend>
                <div className="space-y-2">
                  <label
                    className="text-sm font-medium text-foreground"
                    htmlFor={`business-name-${business.key}`}
                  >
                    {t("businessName")}
                  </label>
                  <Input
                    autoComplete="organization"
                    id={`business-name-${business.key}`}
                    onChange={(event) =>
                      updateBusiness(business.key, { name: event.target.value })
                    }
                    required
                    value={business.name}
                  />
                </div>
                <div className="space-y-3">
                  <label
                    className="text-sm font-medium text-foreground"
                    htmlFor={`business-sector-search-${business.key}`}
                  >
                    {t("sector")}
                  </label>
                  <Input
                    id={`business-sector-search-${business.key}`}
                    onChange={(event) =>
                      updateBusiness(business.key, {
                        search: event.target.value
                      })
                    }
                    placeholder={t("searchSectors")}
                    type="search"
                    value={business.search}
                  />
                  <div className="grid gap-2 sm:grid-cols-2">
                    {cardSectors.map((sector) => {
                      const sectorName =
                        sector.names[locale] ?? sector.names.en ?? sector.id;
                      return (
                        <label
                          className={`flex min-h-12 cursor-pointer items-center gap-3 rounded-xl border p-3 transition-colors hover:border-primary focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2 focus-within:ring-offset-background motion-reduce:transition-none ${
                            business.sectorId === sector.id
                              ? "border-primary bg-primary/5"
                              : "border-border bg-background"
                          }`}
                          key={sector.id}
                        >
                          <input
                            aria-label={sectorName}
                            checked={business.sectorId === sector.id}
                            className="h-4 w-4 accent-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                            name={`business-sector-${business.key}`}
                            onChange={() =>
                              updateBusiness(business.key, {
                                sectorId: sector.id
                              })
                            }
                            required
                            type="radio"
                            value={sector.id}
                          />
                          <span className="text-sm font-medium text-foreground">
                            {sectorName}
                          </span>
                        </label>
                      );
                    })}
                  </div>
                </div>
                {business.sectorId === "generic_other" ? (
                  <div className="space-y-2">
                    <label
                      className="text-sm font-medium text-foreground"
                      htmlFor={`business-description-${business.key}`}
                    >
                      {t("otherDescription")}
                    </label>
                    <textarea
                      className="min-h-24 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-sm outline-none transition-colors placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:cursor-not-allowed disabled:opacity-50 motion-reduce:transition-none"
                      id={`business-description-${business.key}`}
                      onChange={(event) =>
                        updateBusiness(business.key, {
                          description: event.target.value
                        })
                      }
                      placeholder={t("otherDescriptionPlaceholder")}
                      required
                      value={business.description}
                    />
                  </div>
                ) : (
                  <div className="space-y-2">
                    <label
                      className="text-sm font-medium text-foreground"
                      htmlFor={`business-description-${business.key}`}
                    >
                      {t("shortDescription")}
                    </label>
                    <textarea
                      className="min-h-24 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-sm outline-none transition-colors placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:cursor-not-allowed disabled:opacity-50 motion-reduce:transition-none"
                      id={`business-description-${business.key}`}
                      onChange={(event) =>
                        updateBusiness(business.key, {
                          description: event.target.value
                        })
                      }
                      placeholder={t("shortDescription")}
                      value={business.description}
                    />
                  </div>
                )}
                <fieldset className="space-y-2">
                  <legend className="text-sm font-medium text-foreground">
                    {t("stage")}
                  </legend>
                  {(["running", "idea"] as const).map((stage) => (
                    <label
                      className={`flex cursor-pointer items-center gap-3 rounded-xl border p-3 transition-colors hover:border-primary focus-within:ring-2 focus-within:ring-ring motion-reduce:transition-none ${
                        business.stage === stage
                          ? "border-primary bg-primary/5"
                          : "border-border bg-background"
                      }`}
                      key={stage}
                    >
                      <input
                        checked={business.stage === stage}
                        className="h-4 w-4 accent-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        name={`business-stage-${business.key}`}
                        onChange={() => updateBusiness(business.key, { stage })}
                        type="radio"
                        value={stage}
                      />
                      <span className="text-sm text-foreground">
                        {t(stage === "running" ? "haveBusiness" : "willMakeBusiness")}
                      </span>
                    </label>
                  ))}
                </fieldset>
                {businesses.length > 1 ? (
                  <Button
                    aria-label={t("removeBusiness", {
                      number: index + 1
                    })}
                    disabled={isSaving}
                    onClick={() => removeBusiness(business.key)}
                    type="button"
                    variant="outline"
                  >
                    {t("removeBusinessShort")}
                  </Button>
                ) : null}
              </fieldset>
            );
          })}
          {saveFailed ? (
            <div className="space-y-2" role="alert">
              <p className="text-sm text-destructive">
                {businessLimitReached ? t("businessPlanLimit") : t("saveFailed")}
              </p>
              {businessLimitReached ? (
                <Link
                  className="inline-flex rounded-sm text-sm font-medium text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  href="/app/billing"
                >
                  {t("upgradePlan")}
                </Link>
              ) : null}
            </div>
          ) : null}
          <div className="flex flex-col gap-3 sm:flex-row">
            <Button
              className="sm:flex-1"
              disabled={isSaving}
              onClick={addBusiness}
              type="button"
              variant="outline"
            >
              {t("addAnotherBusiness")}
            </Button>
            <Button
              className="sm:flex-1"
              disabled={isSaving || businesses.length === 0}
              loading={isSaving}
              type="submit"
            >
              {isSaving
                ? t("saving")
                : t(isDialog ? "addDialogSubmit" : "continue")}
            </Button>
          </div>
        </form>
      </section>
    </main>
  );
}

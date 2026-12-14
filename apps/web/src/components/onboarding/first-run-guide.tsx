"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import type { UserRole } from "@/lib/auth";

const destinations: Record<UserRole, readonly string[]> = {
  tadbirkor: ["/app/finadvisor", "/accounting/daily", "/investors"],
  buxgalter: ["/accounting", "/accounting/inventory", "/accounting/daily"],
  investor: ["/investors", "/investors/kyc", "/investors/saved"]
};

const goals = [
  "start_business",
  "grow_business",
  "get_loan",
  "invest"
] as const;

type OnboardingGoal = (typeof goals)[number];
type GoalChoice = OnboardingGoal | "skipped" | null;

const goalDestinations: Record<
  OnboardingGoal,
  Record<UserRole, string>
> = {
  start_business: {
    tadbirkor: "/app/finadvisor",
    buxgalter: "/accounting",
    investor: "/investors"
  },
  grow_business: {
    tadbirkor: "/accounting/daily",
    buxgalter: "/accounting/daily",
    investor: "/investors"
  },
  get_loan: {
    tadbirkor: "/calculators/loan",
    buxgalter: "/calculators/loan",
    investor: "/calculators/loan"
  },
  invest: {
    tadbirkor: "/investors",
    buxgalter: "/accounting",
    investor: "/investors"
  }
};

function isOnboardingGoal(value: string | null): value is OnboardingGoal {
  return goals.some((goal) => goal === value);
}

function isUserRole(role: unknown): role is UserRole {
  return role === "tadbirkor" || role === "buxgalter" || role === "investor";
}

export function FirstRunGuide() {
  const t = useTranslations("firstRun");
  const pathname = usePathname();
  const session = useSession();
  const [loadedKey, setLoadedKey] = useState<string>();
  const [checkedSteps, setCheckedSteps] = useState<number[]>([]);
  const [isComplete, setIsComplete] = useState(false);
  const [isOpen, setIsOpen] = useState(true);
  const [tourStep, setTourStep] = useState<number | null>(null);
  const [storageError, setStorageError] = useState(false);
  const [goalChoice, setGoalChoice] = useState<GoalChoice>(null);
  const [selectedGoal, setSelectedGoal] = useState<OnboardingGoal>();

  const role = session.data?.user.role;
  const guideRole = isUserRole(role) ? role : undefined;
  const userId = session.data?.user.id;
  const section = pathname.split("/")[2];
  const isProductRoute = ["app", "accounting", "investors"].includes(section ?? "");
  const goalStorageKey =
    session.status === "authenticated" && userId && !session.data?.user.isDemo
      ? `finadvisor:first-run-goal:v1:${userId}`
      : undefined;
  const storageKey =
    session.status === "authenticated" &&
    userId &&
    guideRole &&
    !session.data?.user.isDemo
      ? `finadvisor:first-run:v1:${userId}:${guideRole}`
      : undefined;

  useEffect(() => {
    if (!storageKey || !goalStorageKey || !isProductRoute) return;

    setLoadedKey(undefined);
    setTourStep(null);
    try {
      const saved = window.localStorage.getItem(storageKey)?.split(",") ?? [];
      const completed = [0, 1, 2].filter((step) =>
        saved.includes(`step-${step}`)
      );
      const isFinished = saved.includes("done");
      setCheckedSteps(completed);
      setIsComplete(isFinished);
      setIsOpen(!isFinished);
      const savedGoal = window.localStorage.getItem(goalStorageKey);
      const nextGoal =
        savedGoal === "skipped" || isOnboardingGoal(savedGoal)
          ? savedGoal
          : null;
      setGoalChoice(nextGoal);
      setSelectedGoal(isOnboardingGoal(savedGoal) ? savedGoal : undefined);
      setStorageError(false);
    } catch (error) {
      if (!(error instanceof DOMException)) throw error;
      setCheckedSteps([]);
      setIsComplete(false);
      setIsOpen(true);
      setGoalChoice(null);
      setSelectedGoal(undefined);
      setStorageError(true);
    }
    setLoadedKey(storageKey);
  }, [goalStorageKey, isProductRoute, storageKey]);

  if (
    !storageKey ||
    !goalStorageKey ||
    !guideRole ||
    !isProductRoute ||
    loadedKey !== storageKey
  ) {
    return null;
  }

  const activeStorageKey = storageKey;
  const activeGoalStorageKey = goalStorageKey;

  function saveProgress(steps: number[], complete: boolean) {
    const values = [
      ...steps.map((step) => `step-${step}`),
      ...(complete ? ["done"] : [])
    ];
    try {
      window.localStorage.setItem(activeStorageKey, values.join(","));
      setStorageError(false);
    } catch (error) {
      if (!(error instanceof DOMException)) throw error;
      setStorageError(true);
    }
  }

  function saveGoal(nextGoal: Exclude<GoalChoice, null>) {
    let goalSaved = false;
    try {
      window.localStorage.setItem(activeGoalStorageKey, nextGoal);
      setStorageError(false);
      goalSaved = true;
    } catch (error) {
      if (!(error instanceof DOMException)) throw error;
      setStorageError(true);
    }

    setGoalChoice(nextGoal);
    setSelectedGoal(nextGoal === "skipped" ? undefined : nextGoal);
    if (nextGoal !== "skipped") {
      setCheckedSteps([]);
      setIsComplete(false);
      setIsOpen(true);
      if (goalSaved) saveProgress([], false);
    }
  }

  function toggleStep(step: number) {
    const next = checkedSteps.includes(step)
      ? checkedSteps.filter((item) => item !== step)
      : [...checkedSteps, step].sort();
    setCheckedSteps(next);
    setIsComplete(false);
    saveProgress(next, false);
  }

  function completeChecklist() {
    setIsComplete(true);
    setIsOpen(false);
    saveProgress(checkedSteps, true);
  }

  if (goalChoice === null) {
    return (
      <aside className="mx-auto my-5 w-full max-w-7xl px-page">
        <div className="rounded-xl border border-border bg-card p-5 shadow-sm sm:p-6">
          <h2 className="text-xl font-semibold">{t("title")}</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {t("description")}
          </p>
          <fieldset className="mt-5 space-y-3">
            <legend className="font-semibold">{t("goalPromptTitle")}</legend>
            <p className="text-sm text-muted-foreground">
              {t("goalPromptDescription")}
            </p>
            {goals.map((goal) => (
              <label
                className="flex cursor-pointer gap-3 rounded-lg border border-border bg-background p-3 hover:border-primary focus-within:ring-2 focus-within:ring-ring"
                key={goal}
              >
                <input
                  checked={selectedGoal === goal}
                  className="mt-1 size-4 shrink-0 accent-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                  name="first-run-goal"
                  onChange={() => setSelectedGoal(goal)}
                  type="radio"
                  value={goal}
                />
                <span className="font-medium">{t(`goals.${goal}.label`)}</span>
              </label>
            ))}
          </fieldset>
          <div className="mt-5 flex flex-wrap gap-2">
            <Button
              disabled={!selectedGoal}
              onClick={() => {
                if (selectedGoal) saveGoal(selectedGoal);
              }}
            >
              {t("saveGoal")}
            </Button>
            <Button onClick={() => saveGoal("skipped")} variant="outline">
              {t("skipGoal")}
            </Button>
          </div>
          {storageError ? (
            <p className="mt-4 text-sm text-destructive" role="alert">
              {t("storageError")}
            </p>
          ) : null}
        </div>
      </aside>
    );
  }

  const roleDestinations = destinations[guideRole];
  const roleKey = guideRole;
  const goal = goalChoice !== "skipped" ? goalChoice : undefined;
  const goalDashboard = goal ? (
    <section
      aria-labelledby="first-run-goal-title"
      className="mb-5 rounded-lg border border-border bg-background p-4"
    >
      <p className="text-sm font-medium text-muted-foreground">
        {t("selectedGoal")}
      </p>
      <h3 className="mt-1 font-semibold" id="first-run-goal-title">
        {t(`goals.${goal}.dashboardTitle`)}
      </h3>
      <p className="mt-1 text-sm text-muted-foreground">
        {t(`goals.${goal}.dashboardDescription`)}
      </p>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Link
          className="rounded-sm text-sm font-medium text-primary underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          href={goalDestinations[goal][guideRole]}
        >
          {t(`goals.${goal}.action`)}
        </Link>
        <Button
          onClick={() => {
            setSelectedGoal(goal);
            setGoalChoice(null);
          }}
          variant="ghost"
        >
          {t("changeGoal")}
        </Button>
      </div>
    </section>
  ) : (
    <Button
      className="mb-5"
      onClick={() => setGoalChoice(null)}
      variant="ghost"
    >
      {t("changeGoal")}
    </Button>
  );
  const checklistItems = roleDestinations.map((href, index) => {
    if (goal && index === 0) {
      return {
        href: goalDestinations[goal][guideRole],
        title: t(`goals.${goal}.firstStepTitle`),
        description: t(`goals.${goal}.firstStepDescription`),
        action: t(`goals.${goal}.action`)
      };
    }

    return {
      href,
      title: t(`roles.${roleKey}.checklist.${index}.title`),
      description: t(`roles.${roleKey}.checklist.${index}.description`),
      action: t(`roles.${roleKey}.checklist.${index}.action`)
    };
  });

  return (
    <aside className="mx-auto my-5 w-full max-w-7xl px-page">
      <div className="rounded-xl border border-border bg-card p-5 shadow-sm sm:p-6">
        <h2 className="text-xl font-semibold">{t("title")}</h2>
        <p className="mt-1 text-sm text-muted-foreground">{t("description")}</p>
        {goalDashboard}

        {isComplete && !isOpen ? (
          <Button onClick={() => setIsOpen(true)} variant="outline">
            {t("reopen")}
          </Button>
        ) : (
        <div className="mt-5 grid gap-6 lg:grid-cols-2">
          <section aria-labelledby="first-run-checklist-title">
            <h3 className="font-semibold" id="first-run-checklist-title">
              {goal ? t(`goals.${goal}.checklistTitle`) : t("checklistTitle")}
            </h3>
            {goal ? (
              <p className="mt-1 text-sm text-muted-foreground">
                {t(`goals.${goal}.checklistDescription`)}
              </p>
            ) : null}
            <ol className="mt-3 space-y-4">
              {checklistItems.map((item, index) => {
                return (
                  <li className="flex gap-3" key={`step-${index}`}>
                    <input
                      aria-label={item.title}
                      checked={checkedSteps.includes(index)}
                      className="mt-1 size-4 shrink-0 accent-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                      onChange={() => toggleStep(index)}
                      type="checkbox"
                    />
                    <div className="min-w-0">
                      <p className="font-medium">{item.title}</p>
                      <p className="mt-1 text-sm text-muted-foreground">
                        {item.description}
                      </p>
                      <Link
                        className="mt-2 inline-flex rounded-sm text-sm font-medium text-primary underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        href={item.href}
                      >
                        {item.action}
                      </Link>
                    </div>
                  </li>
                );
              })}
            </ol>
            <Button
              className="mt-5"
              disabled={checkedSteps.length !== roleDestinations.length}
              onClick={completeChecklist}
            >
              {t("markComplete")}
            </Button>
          </section>

          <section aria-labelledby="first-run-tour-title">
            <h3 className="font-semibold" id="first-run-tour-title">
              {t("tourTitle")}
            </h3>
            {tourStep === null ? (
              <Button
                className="mt-3"
                onClick={() => setTourStep(0)}
                variant="outline"
              >
                {t("startTour")}
              </Button>
            ) : (
              <div
                aria-live="polite"
                className="mt-3 rounded-lg border border-border bg-background p-4"
                role="region"
                aria-label={t("tourTitle")}
              >
                <p className="text-sm text-muted-foreground">
                  {t("tourProgress", {
                    current: tourStep + 1,
                    total: roleDestinations.length
                  })}
                </p>
                <h4 className="mt-2 font-semibold">
                  {t(`roles.${roleKey}.tour.${tourStep}.title`)}
                </h4>
                <p className="mt-1 text-sm text-muted-foreground">
                  {t(`roles.${roleKey}.tour.${tourStep}.description`)}
                </p>
                <Link
                  className="mt-3 inline-flex rounded-sm text-sm font-medium text-primary underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  href={roleDestinations[tourStep]}
                >
                  {t(`roles.${roleKey}.tour.${tourStep}.action`)}
                </Link>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Button
                    disabled={tourStep === 0}
                    onClick={() => setTourStep(tourStep - 1)}
                    variant="outline"
                  >
                    {t("previous")}
                  </Button>
                  {tourStep === roleDestinations.length - 1 ? (
                    <Button onClick={() => setTourStep(null)}>
                      {t("finishTour")}
                    </Button>
                  ) : (
                    <Button onClick={() => setTourStep(tourStep + 1)}>
                      {t("next")}
                    </Button>
                  )}
                  <Button
                    onClick={() => setTourStep(null)}
                    variant="ghost"
                  >
                    {t("skipTour")}
                  </Button>
                </div>
              </div>
            )}
          </section>
        </div>
        )}

        {storageError ? (
          <p className="mt-4 text-sm text-destructive" role="alert">
            {t("storageError")}
          </p>
        ) : null}
      </div>
    </aside>
  );
}

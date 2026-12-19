"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Icon, type IconName } from "@/components/ui/icon";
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

const goalIcons: Record<OnboardingGoal, IconName> = {
  start_business: "briefcase",
  grow_business: "chart",
  get_loan: "bank",
  invest: "coins"
};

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
        <div className="relative isolate overflow-hidden rounded-2xl border border-primary/20 bg-card shadow-sm">
          <div
            aria-hidden="true"
            className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-primary via-primary/70 to-primary/10"
          />
          <div className="grid gap-7 p-5 pt-7 sm:p-7 sm:pt-8 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:gap-10">
            <header className="max-w-md">
              <span className="inline-flex size-11 items-center justify-center rounded-xl bg-primary/10 text-primary">
                <Icon className="size-5" name="sparkles" />
              </span>
              <h2 className="mt-4 text-xl font-semibold tracking-tight sm:text-2xl">
                {t("title")}
              </h2>
              <p className="mt-2 text-sm leading-6 text-muted-foreground">
                {t("description")}
              </p>
            </header>

            <div className="min-w-0">
              <fieldset>
                <legend className="text-base font-semibold tracking-tight">
                  {t("goalPromptTitle")}
                </legend>
                <p className="mt-1.5 text-sm leading-6 text-muted-foreground">
                  {t("goalPromptDescription")}
                </p>
                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  {goals.map((goal) => {
                    const selected = selectedGoal === goal;
                    return (
                      <label
                        className={`group flex min-h-20 cursor-pointer items-center gap-3 rounded-xl border p-3.5 transition-all motion-reduce:transition-none focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2 focus-within:ring-offset-card sm:p-4 ${
                          selected
                            ? "border-primary bg-primary/10 shadow-sm"
                            : "border-border bg-background hover:border-primary/50 hover:bg-muted/40 hover:shadow-sm motion-safe:hover:-translate-y-0.5"
                        }`}
                        key={goal}
                      >
                        <input
                          checked={selected}
                          className="size-4 shrink-0 accent-primary focus-visible:outline-none"
                          name="first-run-goal"
                          onChange={() => setSelectedGoal(goal)}
                          type="radio"
                          value={goal}
                        />
                        <span
                          aria-hidden="true"
                          className={`flex size-10 shrink-0 items-center justify-center rounded-lg transition-colors motion-reduce:transition-none ${
                            selected
                              ? "bg-primary/15 text-primary"
                              : "bg-muted text-muted-foreground group-hover:text-primary"
                          }`}
                        >
                          <Icon className="size-5" name={goalIcons[goal]} />
                        </span>
                        <span className="min-w-0 flex-1 text-sm font-semibold leading-5">
                          {t(`goals.${goal}.label`)}
                        </span>
                        {selected ? (
                          <Icon
                            className="size-4 shrink-0 text-primary"
                            name="check"
                          />
                        ) : null}
                      </label>
                    );
                  })}
                </div>
              </fieldset>

              <div className="mt-5 flex flex-wrap gap-2">
                <Button
                  disabled={!selectedGoal}
                  onClick={() => {
                    if (selectedGoal) saveGoal(selectedGoal);
                  }}
                >
                  {t("saveGoal")}
                  <Icon className="size-4" name="arrowRight" />
                </Button>
                <Button onClick={() => saveGoal("skipped")} variant="outline">
                  {t("skipGoal")}
                </Button>
              </div>
            </div>
          </div>
          {storageError ? (
            <p className="mx-5 mb-5 text-sm text-destructive sm:mx-7" role="alert">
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
      className="relative mb-5 overflow-hidden rounded-2xl border border-primary/20 bg-primary/5"
    >
      <div
        aria-hidden="true"
        className="absolute inset-y-0 left-0 w-1 bg-primary/60"
      />
      <div className="flex flex-col gap-4 p-4 pl-5 sm:flex-row sm:items-center sm:gap-5 sm:p-5 sm:pl-6">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
          <Icon className="size-5" name={goalIcons[goal]} />
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold uppercase tracking-wide text-primary">
            {t("selectedGoal")}
          </p>
          <h3 className="mt-1 font-semibold" id="first-run-goal-title">
            {t(`goals.${goal}.dashboardTitle`)}
          </h3>
          <p className="mt-1 text-sm leading-5 text-muted-foreground">
            {t(`goals.${goal}.dashboardDescription`)}
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          <Button asChild size="sm">
            <Link href={goalDestinations[goal][guideRole]}>
              {t(`goals.${goal}.action`)}
              <Icon className="size-4" name="arrowRight" />
            </Link>
          </Button>
          <Button
            onClick={() => {
              setSelectedGoal(goal);
              setGoalChoice(null);
            }}
            size="sm"
            variant="outline"
          >
            {t("changeGoal")}
          </Button>
        </div>
      </div>
    </section>
  ) : (
    <Button className="mb-5" onClick={() => setGoalChoice(null)} size="sm" variant="outline">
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
      <div className="relative isolate overflow-hidden rounded-2xl border border-primary/20 bg-card shadow-sm">
        <div
          aria-hidden="true"
          className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-primary via-primary/60 to-primary/10"
        />
        <div className="p-4 pt-6 sm:p-6 sm:pt-7">
          <header className="mb-5 flex items-start gap-3">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
              <Icon className="size-5" name="sparkles" />
            </span>
            <div className="min-w-0">
              <h2 className="text-xl font-semibold tracking-tight sm:text-2xl">
                {t("title")}
              </h2>
              <p className="mt-1 text-sm leading-5 text-muted-foreground">
                {t("description")}
              </p>
            </div>
          </header>

          {goalDashboard}

          {isComplete && !isOpen ? (
            <Button onClick={() => setIsOpen(true)} variant="outline">
              {t("reopen")}
            </Button>
          ) : (
            <div className="grid gap-4 lg:grid-cols-[minmax(0,1.35fr)_minmax(16rem,0.65fr)]">
              <section
                aria-labelledby="first-run-checklist-title"
                className="rounded-2xl border border-border bg-background/70 p-4 sm:p-5"
              >
                <div className="flex items-start gap-3">
                  <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon className="size-4" name="fileCheck" />
                  </span>
                  <div className="min-w-0">
                    <h3
                      className="font-semibold tracking-tight"
                      id="first-run-checklist-title"
                    >
                      {goal
                        ? t(`goals.${goal}.checklistTitle`)
                        : t("checklistTitle")}
                    </h3>
                    {goal ? (
                      <p className="mt-1 text-sm leading-5 text-muted-foreground">
                        {t(`goals.${goal}.checklistDescription`)}
                      </p>
                    ) : null}
                  </div>
                </div>
                <ol className="mt-4 grid gap-2.5">
                  {checklistItems.map((item, index) => {
                    const checked = checkedSteps.includes(index);
                    return (
                      <li
                        className={`rounded-xl border p-3 transition-colors motion-reduce:transition-none ${
                          checked
                            ? "border-success/30 bg-success/5"
                            : "border-border bg-card"
                        }`}
                        key={`step-${index}`}
                      >
                        <div className="flex items-start gap-3">
                          <input
                            aria-label={item.title}
                            checked={checked}
                            className={`mt-0.5 size-4 shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 ${
                              checked ? "accent-success" : "accent-primary"
                            }`}
                            onChange={() => toggleStep(index)}
                            type="checkbox"
                          />
                          <div className="min-w-0 flex-1">
                            <p
                              className={`text-sm font-semibold leading-5 ${
                                checked
                                  ? "text-muted-foreground line-through"
                                  : "text-foreground"
                              }`}
                            >
                              {item.title}
                            </p>
                            <p className="mt-1 text-sm leading-5 text-muted-foreground">
                              {item.description}
                            </p>
                            <Link
                              className="mt-2 inline-flex items-center gap-1 rounded-sm text-sm font-medium text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                              href={item.href}
                            >
                              {item.action}
                              <Icon
                                className="size-3.5"
                                name="arrowRight"
                              />
                            </Link>
                          </div>
                          {checked ? (
                            <Icon
                              className="size-4 shrink-0 text-success"
                              name="check"
                            />
                          ) : null}
                        </div>
                      </li>
                    );
                  })}
                </ol>
                <Button
                  className="mt-4 w-full sm:w-auto"
                  disabled={checkedSteps.length !== roleDestinations.length}
                  onClick={completeChecklist}
                  variant="outline"
                >
                  {t("markComplete")}
                  <Icon className="size-4" name="check" />
                </Button>
              </section>

              <section
                aria-labelledby="first-run-tour-title"
                className="rounded-2xl border border-border bg-background/70 p-4 sm:p-5"
              >
                <div className="flex items-start gap-3">
                  <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon className="size-4" name="target" />
                  </span>
                  <h3
                    className="pt-1.5 font-semibold tracking-tight"
                    id="first-run-tour-title"
                  >
                    {t("tourTitle")}
                  </h3>
                </div>
                {tourStep === null ? (
                  <Button
                    className="mt-4 w-full"
                    onClick={() => setTourStep(0)}
                    variant="outline"
                  >
                    {t("startTour")}
                    <Icon className="size-4" name="arrowRight" />
                  </Button>
                ) : (
                  <div
                    aria-live="polite"
                    className="mt-4 rounded-xl border border-primary/20 bg-card p-4"
                    role="region"
                    aria-label={t("tourTitle")}
                  >
                    <p className="inline-flex rounded-full bg-primary/10 px-2.5 py-1 text-xs font-medium text-primary">
                      {t("tourProgress", {
                        current: tourStep + 1,
                        total: roleDestinations.length
                      })}
                    </p>
                    <h4 className="mt-3 font-semibold">
                      {t(`roles.${roleKey}.tour.${tourStep}.title`)}
                    </h4>
                    <p className="mt-1 text-sm leading-5 text-muted-foreground">
                      {t(`roles.${roleKey}.tour.${tourStep}.description`)}
                    </p>
                    <Link
                      className="mt-3 inline-flex items-center gap-1 rounded-sm text-sm font-medium text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      href={roleDestinations[tourStep]}
                    >
                      {t(`roles.${roleKey}.tour.${tourStep}.action`)}
                      <Icon className="size-3.5" name="arrowRight" />
                    </Link>
                    <div className="mt-4 flex flex-wrap gap-2 border-t border-border pt-4">
                      <Button
                        disabled={tourStep === 0}
                        onClick={() => setTourStep(tourStep - 1)}
                        size="sm"
                        variant="outline"
                      >
                        {t("previous")}
                      </Button>
                      {tourStep === roleDestinations.length - 1 ? (
                        <Button
                          onClick={() => setTourStep(null)}
                          size="sm"
                        >
                          {t("finishTour")}
                        </Button>
                      ) : (
                        <Button
                          onClick={() => setTourStep(tourStep + 1)}
                          size="sm"
                        >
                          {t("next")}
                          <Icon className="size-3.5" name="arrowRight" />
                        </Button>
                      )}
                      <Button
                        onClick={() => setTourStep(null)}
                        size="sm"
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
      </div>
    </aside>
  );
}

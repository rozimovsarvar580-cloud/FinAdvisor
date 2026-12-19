"use client";

import { useEffect, useState } from "react";
import { useTheme } from "next-themes";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";

export function ThemeToggle({ testId }: { testId?: string }) {
  const { resolvedTheme, setTheme } = useTheme();
  const t = useTranslations("common");
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  const isDark = mounted && resolvedTheme === "dark";

  return (
    <Button
      aria-label={t("theme")}
      aria-pressed={mounted ? isDark : undefined}
      data-testid={testId}
      disabled={!mounted}
      onClick={() => {
        document.documentElement.classList.add("theme-transition");
        setTheme(isDark ? "light" : "dark");
        window.setTimeout(() => {
          document.documentElement.classList.remove("theme-transition");
        }, 300);
      }}
      size="icon"
      variant="ghost"
    >
      <Icon className="h-5 w-5" name={isDark ? "sun" : "moon"} />
    </Button>
  );
}

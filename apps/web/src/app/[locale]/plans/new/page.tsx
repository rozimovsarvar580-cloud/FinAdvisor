import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Link } from "@/i18n/navigation";

const locales = ["uz", "ru", "en"] as const;

export default async function NewPlanPage({
  params
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!locales.includes(locale as (typeof locales)[number])) notFound();

  const t = await getTranslations({ locale, namespace: "routeCopy" });
  return (
    <main className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-3xl items-center px-page py-10">
      <Card className="w-full p-6 text-center sm:p-10">
        <p className="text-sm font-semibold uppercase tracking-[0.18em] text-primary">
          FinAdvisor
        </p>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight">
          {t("plans.newTitle")}
        </h1>
        <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-muted-foreground">
          {t("plans.newDescription")}
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Button asChild>
            <Link href="/app/finadvisor">{t("common.createPlan")}</Link>
          </Button>
          <Button asChild variant="outline">
            <Link href="/plans">{t("common.backToPlans")}</Link>
          </Button>
        </div>
      </Card>
    </main>
  );
}

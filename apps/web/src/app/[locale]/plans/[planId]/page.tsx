import { notFound } from "next/navigation";

import { SavedPlanDetails } from "@/components/finadvisor/saved-plan-details";

const locales = ["uz", "ru", "en"] as const;

export function generateStaticParams() {
  return locales.map((locale) => ({ locale, planId: "plan-001" }));
}

export default async function PlanDetailsPage({
  params
}: {
  params: Promise<{ locale: string; planId: string }>;
}) {
  const { locale, planId } = await params;
  if (!locales.includes(locale as (typeof locales)[number]) || !planId) {
    notFound();
  }

  return <SavedPlanDetails planId={planId} />;
}

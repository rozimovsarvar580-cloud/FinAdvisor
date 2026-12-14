import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { Card } from "@/components/ui/card";
import { isSupportedLocale } from "@/lib/locales";
import {
  buildSectorMetadata,
  buildSectorStructuredData
} from "@/lib/site-metadata";
import {
  findSectorSummary,
  getSectorRegistry
} from "@/lib/sector-registry";

const exampleFields = {
  capacity_utilization: [
    "capacityUnits",
    "turnsOrOccupancy",
    "operatingDaysPerMonth",
    "utilizationPercent",
    "averageTicket"
  ],
  unit_sales: ["unitsPerMonth", "pricePerUnit"],
  hourly_service: ["staffHoursPerMonth", "hourlyRate", "utilizationPercent"],
  recurring: [
    "startingSubscribers",
    "averageRevenuePerUser",
    "monthlyChurnPercent"
  ],
  project_based: ["projectOpportunities", "averageProjectValue", "conversionPercent"]
} as const;

type SectorPageProps = {
  params: { locale: string; sector: string };
};

export function generateStaticParams() {
  return getSectorRegistry().map(({ id }) => ({ sector: id }));
}

export async function generateMetadata({
  params
}: SectorPageProps): Promise<Metadata> {
  if (!isSupportedLocale(params.locale)) notFound();
  const sector = findSectorSummary(params.sector);
  if (!sector) notFound();
  return buildSectorMetadata(
    params.locale,
    sector.id,
    sector.names[params.locale]
  );
}

export default async function SectorLandingPage({ params }: SectorPageProps) {
  if (!isSupportedLocale(params.locale)) notFound();
  const sector = findSectorSummary(params.sector);
  if (!sector) notFound();

  const t = await getTranslations({
    locale: params.locale,
    namespace: "sectorLanding"
  });
  const fieldLabels = await getTranslations({
    locale: params.locale,
    namespace: "finadvisor.wizard.sector.revenueFields"
  });
  const sampleValues = await getTranslations({
    locale: params.locale,
    namespace: "sectorLanding.sampleValues"
  });
  const sectorName = sector.names[params.locale];
  const structuredData = buildSectorStructuredData(
    params.locale,
    sector.id,
    sectorName
  );

  return (
    <main className="mx-auto min-h-screen max-w-5xl space-y-8 px-page py-12">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify(structuredData).replace(/</g, "\\u003c")
        }}
      />
      <header className="max-w-3xl space-y-4">
        <p className="text-sm font-semibold uppercase tracking-[0.16em] text-primary">
          {t("eyebrow")}
        </p>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-5xl">
          {t("title", { sector: sectorName })}
        </h1>
        <p className="text-base leading-7 text-muted-foreground sm:text-lg">
          {t("description", { sector: sectorName })}
        </p>
      </header>

      <Card className="space-y-4 p-6 sm:p-8">
        <h2 className="text-xl font-semibold">{t("exampleTitle")}</h2>
        <p className="text-sm leading-6 text-muted-foreground">
          {t("exampleDescription")}
        </p>
        <ul className="grid gap-3 sm:grid-cols-2">
          {exampleFields[sector.revenueModelType].map((field) => (
            <li className="rounded-xl border border-border bg-muted/40 p-4" key={field}>
              <p className="text-xs font-semibold uppercase tracking-wide text-primary">
                {t("exampleTag")}
              </p>
              <p className="mt-2 text-sm font-medium">{fieldLabels(field)}</p>
              <p className="mt-1 text-sm text-muted-foreground">
                {sampleValues(field)}
              </p>
            </li>
          ))}
        </ul>
      </Card>

      <div className="flex flex-wrap gap-3">
        <Link
          className="inline-flex min-h-11 items-center justify-center rounded-xl bg-primary px-5 py-3 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background motion-reduce:transition-none"
          href={`/${params.locale}/app/finadvisor?sector=${encodeURIComponent(sector.id)}`}
        >
          {t("startPlan")}
        </Link>
        <Link
          className="inline-flex min-h-11 items-center justify-center rounded-xl border border-border px-5 py-3 text-sm font-semibold transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background motion-reduce:transition-none"
          href={`/${params.locale}`}
        >
          {t("backToHome")}
        </Link>
      </div>
    </main>
  );
}

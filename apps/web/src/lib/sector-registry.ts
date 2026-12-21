import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import type { Locale } from "@/lib/locales";

export type SectorSummary = {
  id: string;
  names: Record<Locale, string>;
  revenueModelType:
    | "capacity_utilization"
    | "unit_sales"
    | "hourly_service"
    | "recurring"
    | "project_based";
};

function readRegistrySource(): string {
  const paths = [
    join(process.cwd(), "src", "data", "sectors.yaml"),
    join(
      process.cwd(),
      "..",
      "..",
      "packages",
      "finance-engine",
      "src",
      "finance_engine",
      "sectors.yaml"
    )
  ];
  const path = paths.find(existsSync);
  if (!path) {
    throw new Error("The finance-engine sector registry is unavailable");
  }
  return readFileSync(path, "utf8");
}

export function getSectorRegistry(): SectorSummary[] {
  const source = readRegistrySource();
  const starts = Array.from(source.matchAll(/^  - id: ([a-z0-9_]+)\s*$/gm));
  if (starts.length === 0) {
    throw new Error("The finance-engine sector registry has no sectors");
  }

  return starts.map((match, index) => {
    const blockStart = (match.index ?? 0) + match[0].length;
    const blockEnd = starts[index + 1]?.index ?? source.length;
    const block = source.slice(blockStart, blockEnd);
    const namesMatch = block.match(
      /^\s+names:\s+\{en:\s*(.*?),\s*ru:\s*(.*?),\s*uz:\s*(.*?)\s*\}\s*$/m
    );
    const revenueModelMatch = block.match(
      /^\s+revenue_model_type:\s*(capacity_utilization|unit_sales|hourly_service|recurring|project_based)\s*$/m
    );
    if (!namesMatch || !revenueModelMatch) {
      throw new Error(`Sector ${match[1]} is missing localized names or revenue model`);
    }

    return {
      id: match[1],
      names: {
        en: namesMatch[1],
        ru: namesMatch[2],
        uz: namesMatch[3]
      },
      revenueModelType: revenueModelMatch[1] as SectorSummary["revenueModelType"]
    };
  });
}

export function findSectorSummary(sectorId: string): SectorSummary | undefined {
  return getSectorRegistry().find((sector) => sector.id === sectorId);
}

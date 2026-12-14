import type { MetadataRoute } from "next";

import { buildSitemapEntries } from "@/lib/site-metadata";
import { getSectorRegistry } from "@/lib/sector-registry";

export default function sitemap(): MetadataRoute.Sitemap {
  return buildSitemapEntries(getSectorRegistry().map(({ id }) => id));
}

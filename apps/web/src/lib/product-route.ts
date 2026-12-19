const productSections = new Set([
  "admin",
  "agent",
  "analysis",
  "accounting",
  "app",
  "business-plan",
  "calculators",
  "dashboard",
  "desktop-agent",
  "investors",
  "onboarding",
  "plans",
  "shared",
  "status",
  "team",
  "wizard"
]);

export function isProductRoutePath(pathname: string | null): boolean {
  const section = pathname?.split("/")[2];
  return productSections.has(section ?? "");
}

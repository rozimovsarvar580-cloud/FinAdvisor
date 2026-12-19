import { SavedPlanReports } from "@/components/finadvisor/saved-plan-reports";

export default async function ReportsPage({
  searchParams
}: {
  searchParams: { planId?: string };
}) {
  return <SavedPlanReports requestedPlanId={searchParams.planId} />;
}

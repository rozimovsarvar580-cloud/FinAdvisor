import { FinAdvisorWorkspace } from "@/components/finadvisor/finadvisor-workspace";

export default function FinAdvisorPage({
  searchParams
}: {
  searchParams: { sector?: string };
}) {
  return <FinAdvisorWorkspace initialSectorId={searchParams.sector} />;
}

import { TeamPanel } from "@/components/team/team-panel";

export default function TeamPage({ params }: { params: { locale: string } }) {
  return <TeamPanel locale={params.locale} />;
}

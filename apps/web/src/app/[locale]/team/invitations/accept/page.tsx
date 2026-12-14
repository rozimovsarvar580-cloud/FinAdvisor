import { AcceptInvitation } from "@/components/team/accept-invitation";

export default function AcceptTeamInvitationPage({
  params,
  searchParams
}: {
  params: { locale: string };
  searchParams: { token?: string | string[] };
}) {
  const rawToken = searchParams.token;
  const token = typeof rawToken === "string" ? rawToken : null;
  return <AcceptInvitation locale={params.locale} token={token} />;
}

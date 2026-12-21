import { forwardTeamRequest } from "@/lib/team-proxy";

export function DELETE(
  request: Request,
  context: { params: { invitationId: string } }
) {
  return forwardTeamRequest(
    request,
    `invitations/${encodeURIComponent(context.params.invitationId)}`,
    "DELETE"
  );
}

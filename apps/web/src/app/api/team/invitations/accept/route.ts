import { forwardTeamRequest } from "@/lib/team-proxy";

export function POST(request: Request) {
  return forwardTeamRequest(request, "invitations/accept", "POST");
}

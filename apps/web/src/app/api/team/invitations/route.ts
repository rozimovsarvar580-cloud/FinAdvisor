import { forwardTeamRequest } from "@/lib/team-proxy";

export function GET(request: Request) {
  return forwardTeamRequest(request, "invitations", "GET");
}

export function POST(request: Request) {
  return forwardTeamRequest(request, "invitations", "POST");
}

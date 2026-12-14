import { forwardWeeklyDigestPreferenceRequest } from "@/lib/weekly-digest-proxy";

export function GET(request: Request) {
  return forwardWeeklyDigestPreferenceRequest(request, "GET");
}

export function PUT(request: Request) {
  return forwardWeeklyDigestPreferenceRequest(request, "PUT");
}

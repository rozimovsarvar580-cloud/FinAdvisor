import { forwardWeeklyDigestUnsubscribeRequest } from "@/lib/weekly-digest-proxy";

export function GET(request: Request) {
  return forwardWeeklyDigestUnsubscribeRequest(request);
}

export function POST(request: Request) {
  return forwardWeeklyDigestUnsubscribeRequest(request);
}

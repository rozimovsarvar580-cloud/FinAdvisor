import { forwardTelegramRequest } from "@/lib/weekly-digest-proxy";

export function GET(request: Request) {
  return forwardTelegramRequest(request, "GET");
}

export function POST(request: Request) {
  return forwardTelegramRequest(request, "POST");
}

export function DELETE(request: Request) {
  return forwardTelegramRequest(request, "DELETE");
}

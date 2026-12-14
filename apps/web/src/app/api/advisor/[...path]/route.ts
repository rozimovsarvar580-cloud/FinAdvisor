import { forwardAdvisorRequest } from "@/lib/advisor-proxy";

type Context = { params: { path: string[] } };

function proxy(request: Request, { params }: Context) {
  return forwardAdvisorRequest(request, params.path, "/advisor");
}

export const GET = proxy;
export const POST = proxy;
export const PATCH = proxy;

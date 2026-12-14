import { getServerSession } from "next-auth";

import { authOptions } from "@/lib/auth";

export async function forwardWeeklyDigestPreferenceRequest(
  request: Request,
  method: "GET" | "PUT"
): Promise<Response> {
  if (method === "PUT") {
    const origin = request.headers.get("origin");
    if (!origin || origin !== new URL(request.url).origin) {
      return new Response(null, { status: 403 });
    }
  }
  const session = await getServerSession(authOptions);
  if (!session?.accessToken) return new Response(null, { status: 401 });

  const headers: Record<string, string> = {
    Authorization: `Bearer ${session.accessToken}`
  };
  let body: string | undefined;
  if (method === "PUT") {
    headers["Content-Type"] = "application/json";
    body = await request.text();
  }

  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  let response: Response;
  try {
    response = await fetch(`${apiUrl}/weekly-digest/preferences`, {
      method,
      headers,
      body,
      cache: "no-store"
    });
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return Response.json(
      { detail: "weekly_digest.service_unavailable" },
      { status: 503 }
    );
  }
  return Response.json(await response.json(), { status: response.status });
}

export async function forwardWeeklyDigestUnsubscribeRequest(
  request: Request
): Promise<Response> {
  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  const query = new URL(request.url).searchParams;
  const endpoint = `${apiUrl}/weekly-digest/unsubscribe?${query.toString()}`;
  let response: Response;
  try {
    response = await fetch(endpoint, {
      method: request.method,
      cache: "no-store"
    });
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return Response.json(
      { detail: "weekly_digest.service_unavailable" },
      { status: 503 }
    );
  }
  return Response.json(await response.json(), { status: response.status });
}

export async function forwardTelegramRequest(
  request: Request,
  method: "GET" | "POST" | "DELETE"
): Promise<Response> {
  if (method !== "GET") {
    const origin = request.headers.get("origin");
    if (!origin || origin !== new URL(request.url).origin) {
      return new Response(null, { status: 403 });
    }
  }
  const session = await getServerSession(authOptions);
  if (!session?.accessToken) return new Response(null, { status: 401 });

  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  let response: Response;
  try {
    response = await fetch(`${apiUrl}/notifications/telegram/${method === "GET" ? "status" : "link"}`, {
      method,
      headers: { Authorization: `Bearer ${session.accessToken}` },
      cache: "no-store"
    });
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return Response.json(
      { detail: "telegram.service_unavailable" },
      { status: 503 }
    );
  }
  return Response.json(await response.json(), { status: response.status });
}

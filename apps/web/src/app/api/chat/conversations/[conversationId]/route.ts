type RouteContext = { params: { conversationId: string } };

function apiUrl() {
  return process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
}

function unavailable() {
  return Response.json({ detail: "chat.service_unavailable" }, { status: 503 });
}

export async function GET(request: Request, context: RouteContext) {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json({ detail: "chat.authentication_required" }, { status: 401 });
  }
  try {
    const response = await fetch(
      `${apiUrl()}/chat/conversations/${encodeURIComponent(context.params.conversationId)}`,
      { headers: { Authorization: authorization }, cache: "no-store" }
    );
    return Response.json(await response.json(), { status: response.status });
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return unavailable();
  }
}

export async function PATCH(request: Request, context: RouteContext) {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json({ detail: "chat.authentication_required" }, { status: 401 });
  }
  let body: string;
  try {
    body = await request.text();
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return Response.json({ detail: "chat.request_unavailable" }, { status: 400 });
  }
  try {
    const response = await fetch(
      `${apiUrl()}/chat/conversations/${encodeURIComponent(context.params.conversationId)}`,
      {
        method: "PATCH",
        headers: {
          Authorization: authorization,
          "Content-Type": "application/json"
        },
        body,
        cache: "no-store"
      }
    );
    return Response.json(await response.json(), { status: response.status });
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return unavailable();
  }
}

export async function DELETE(request: Request, context: RouteContext) {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json({ detail: "chat.authentication_required" }, { status: 401 });
  }
  try {
    const response = await fetch(
      `${apiUrl()}/chat/conversations/${encodeURIComponent(context.params.conversationId)}`,
      { method: "DELETE", headers: { Authorization: authorization }, cache: "no-store" }
    );
    return response.status === 204
      ? new Response(null, { status: 204 })
      : Response.json(await response.json(), { status: response.status });
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return unavailable();
  }
}

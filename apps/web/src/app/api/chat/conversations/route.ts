export async function GET(request: Request) {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json({ detail: "chat.authentication_required" }, { status: 401 });
  }

  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  const query = new URL(request.url).search;
  try {
    const response = await fetch(`${apiUrl}/chat/conversations${query}`, {
      headers: { Authorization: authorization },
      cache: "no-store"
    });
    return Response.json(await response.json(), { status: response.status });
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return Response.json({ detail: "chat.service_unavailable" }, { status: 503 });
  }
}

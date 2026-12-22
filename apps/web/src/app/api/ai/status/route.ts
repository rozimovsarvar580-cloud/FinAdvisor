export async function GET(request: Request) {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json({ detail: "ai.authentication_required" }, { status: 401 });
  }

  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  try {
    const response = await fetch(`${apiUrl}/ai/status`, {
      headers: { Authorization: authorization },
      cache: "no-store"
    });
    return Response.json(await response.json(), { status: response.status });
  } catch {
    return Response.json({ detail: "ai.status_unavailable" }, { status: 503 });
  }
}

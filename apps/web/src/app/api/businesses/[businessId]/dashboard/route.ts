type RouteContext = { params: { businessId: string } };

export async function GET(
  request: Request,
  { params }: RouteContext
) {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json(
      { detail: "businesses.authentication_required" },
      { status: 401 }
    );
  }

  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  const businessId = encodeURIComponent(params.businessId);
  try {
    const response = await fetch(
      `${apiUrl}/businesses/${businessId}/dashboard`,
      {
        headers: { Authorization: authorization },
        cache: "no-store"
      }
    );
    return Response.json(await response.json(), { status: response.status });
  } catch {
    return Response.json(
      { detail: "businesses.service_unavailable" },
      { status: 503 }
    );
  }
}

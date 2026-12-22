type RouteContext = { params: { businessId: string } };

async function forward(
  request: Request,
  businessId: string,
  method: "PATCH" | "POST",
  action?: "archive"
) {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json(
      { detail: "businesses.authentication_required" },
      { status: 401 }
    );
  }

  let body: string | undefined;
  if (method === "PATCH") {
    try {
      body = await request.text();
    } catch {
      return Response.json(
        { detail: "businesses.request_unavailable" },
        { status: 400 }
      );
    }
  }

  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  const businessPath = `${apiUrl}/businesses/${encodeURIComponent(businessId)}`;
  try {
    const response = await fetch(
      action === "archive" ? `${businessPath}/archive` : businessPath,
      {
        method,
        headers: {
          Authorization: authorization,
          ...(body === undefined ? {} : { "Content-Type": "application/json" })
        },
        ...(body === undefined ? {} : { body }),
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

export async function PATCH(
  request: Request,
  { params }: RouteContext
) {
  return forward(request, params.businessId, "PATCH");
}

export async function POST(
  request: Request,
  { params }: RouteContext
) {
  return forward(request, params.businessId, "POST", "archive");
}

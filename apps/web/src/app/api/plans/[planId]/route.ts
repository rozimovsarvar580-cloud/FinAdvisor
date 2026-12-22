export async function GET(
  request: Request,
  context: { params: { planId: string } }
) {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json(
      { detail: "plans.authentication_required" },
      { status: 401 }
    );
  }

  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  try {
    const response = await fetch(
      `${apiUrl}/plans/${encodeURIComponent(context.params.planId)}`,
      {
        headers: { Authorization: authorization },
        cache: "no-store"
      }
    );
    return Response.json(await response.json(), { status: response.status });
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return Response.json(
      { detail: "plans.service_unavailable" },
      { status: 503 }
    );
  }
}

export async function PUT(
  request: Request,
  context: { params: { planId: string } }
) {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json(
      { detail: "plans.authentication_required" },
      { status: 401 }
    );
  }

  let body: string;
  try {
    body = await request.text();
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return Response.json(
      { detail: "plans.request_unavailable" },
      { status: 400 }
    );
  }

  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  let response: Response;
  try {
    response = await fetch(
      `${apiUrl}/plans/${encodeURIComponent(context.params.planId)}`,
      {
        method: "PUT",
        headers: {
          Authorization: authorization,
          "Content-Type": "application/json"
        },
        body,
        cache: "no-store"
      }
    );
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return Response.json(
      { detail: "plans.service_unavailable" },
      { status: 503 }
    );
  }

  return Response.json(await response.json(), { status: response.status });
}

export async function PATCH(
  request: Request,
  context: { params: { planId: string } }
) {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json(
      { detail: "plans.authentication_required" },
      { status: 401 }
    );
  }

  let body: string;
  try {
    body = await request.text();
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return Response.json(
      { detail: "plans.request_unavailable" },
      { status: 400 }
    );
  }

  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  try {
    const response = await fetch(
      `${apiUrl}/plans/${encodeURIComponent(context.params.planId)}`,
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
    return Response.json(
      { detail: "plans.service_unavailable" },
      { status: 503 }
    );
  }
}

export async function DELETE(
  request: Request,
  context: { params: { planId: string } }
) {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json(
      { detail: "plans.authentication_required" },
      { status: 401 }
    );
  }

  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  try {
    const response = await fetch(
      `${apiUrl}/plans/${encodeURIComponent(context.params.planId)}`,
      {
        method: "DELETE",
        headers: { Authorization: authorization },
        cache: "no-store"
      }
    );
    return response.status === 204
      ? new Response(null, { status: 204 })
      : Response.json(await response.json(), { status: response.status });
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return Response.json(
      { detail: "plans.service_unavailable" },
      { status: 503 }
    );
  }
}

const ADVISOR_PROXY_UNAVAILABLE = "advisor.service_unavailable";

export async function forwardAdvisorRequest(
  request: Request,
  path: string[],
  apiPrefix: "/advisor" | "/feedback",
  errorPrefix: "advisor" | "feedback" = "advisor"
): Promise<Response> {
  const authorization = request.headers.get("Authorization");
  if (!authorization) {
    return Response.json({ detail: `${errorPrefix}.sign_in_required` }, { status: 401 });
  }

  const method = request.method;
  if (!["GET", "POST", "PATCH"].includes(method)) {
    return Response.json({ detail: "advisor.method_not_allowed" }, { status: 405 });
  }

  const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
  const encodedPath = path.map((segment) => encodeURIComponent(segment)).join("/");
  const requestUrl = new URL(request.url);
  const query = requestUrl.search;
  const endpoint = `${apiUrl.replace(/\/$/, "")}${apiPrefix}${encodedPath ? `/${encodedPath}` : ""}${query}`;
  const headers = new Headers({ Authorization: authorization });
  const contentType = request.headers.get("Content-Type");
  if (contentType) headers.set("Content-Type", contentType);

  try {
    const upstream = await fetch(endpoint, {
      method,
      headers,
      ...(method === "GET" ? {} : { body: await request.text() }),
      cache: "no-store"
    });
    const responseHeaders = new Headers();
    for (const header of ["Content-Type", "Content-Disposition", "Cache-Control"]) {
      const value = upstream.headers.get(header);
      if (value) responseHeaders.set(header, value);
    }
    return new Response(upstream.body, {
      status: upstream.status,
      headers: responseHeaders
    });
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    const detail =
      errorPrefix === "feedback"
        ? "feedback.service_unavailable"
        : ADVISOR_PROXY_UNAVAILABLE;
    return Response.json({ detail }, { status: 503 });
  }
}

import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { getToken, i18nHandler } = vi.hoisted(() => ({
  getToken: vi.fn(),
  i18nHandler: vi.fn(() => new Response("localized"))
}));

vi.mock("next-auth/jwt", () => ({ getToken }));
vi.mock("next-intl/middleware", () => ({
  default: () => i18nHandler
}));

import middleware from "./middleware";

beforeEach(() => {
  vi.stubEnv("NEXTAUTH_SECRET", "test-secret");
  getToken.mockReset();
  i18nHandler.mockClear();
});

afterEach(() => {
  vi.unstubAllEnvs();
});

<<<<<<< HEAD
function request(path: string, cookies?: Record<string, string>) {
  return new NextRequest(`http://localhost${path}`, {
    headers: {
      "x-forwarded-for": `${Math.random()}`,
=======
function request(
  path: string,
  cookies?: Record<string, string>,
  clientIp = `${Math.random()}`
) {
  return new NextRequest(`http://localhost${path}`, {
    headers: {
      "x-forwarded-for": clientIp,
>>>>>>> loop/work
      ...(cookies
        ? {
            cookie: Object.entries(cookies)
              .map(([key, value]) => `${key}=${value}`)
              .join("; ")
          }
        : {})
    }
<<<<<<< HEAD
=======
  });
}

describe("onboarding route protection", () => {
  it("allows repeated localized page requests from the same client", async () => {
    for (let index = 0; index < 121; index += 1) {
      const response = await middleware(request("/en", undefined, "127.0.0.1"));
      expect(response?.status).toBe(200);
    }

    expect(i18nHandler).not.toHaveBeenCalled();
>>>>>>> loop/work
  });
}

<<<<<<< HEAD
describe("onboarding route protection", () => {
=======
>>>>>>> loop/work
  it("redirects unauthenticated users to the localized sign-in page", async () => {
    getToken.mockResolvedValue(null);

    const response = await middleware(
      request("/uz/app/finadvisor", { finadvisor_token: "forged" })
    );

    expect(response?.status).toBe(307);
    expect(response?.headers.get("location")).toContain("/uz/login");
  });

  it("forces users with an unselected role to role onboarding", async () => {
    getToken.mockResolvedValue({ needsRole: true });

    const response = await middleware(request("/ru/dashboard"));

    expect(response?.status).toBe(307);
    expect(response?.headers.get("location")).toContain("/ru/onboarding/role");
  });

  it("allows pending users through only on the role onboarding route", async () => {
    getToken.mockResolvedValue({ needsRole: true });

    const response = await middleware(request("/en/onboarding/role"));

    expect(response?.status).toBe(200);
<<<<<<< HEAD
=======
    expect(response?.headers.get("x-middleware-request-x-next-intl-locale")).toBe(
      "en"
    );
  });

  it("forwards the locale for localized routes without rewriting back to themselves", async () => {
    const response = await middleware(request("/en/about"));

    expect(response?.headers.get("x-middleware-request-x-next-intl-locale")).toBe(
      "en"
    );
    expect(response?.headers.get("x-middleware-rewrite")).toBeNull();
    expect(i18nHandler).not.toHaveBeenCalled();
  });

  it("uses next-intl routing for an unlocalized path", async () => {
    const response = await middleware(request("/"));

    expect(response?.status).toBe(200);
>>>>>>> loop/work
    expect(i18nHandler).toHaveBeenCalledOnce();
  });

  it("redirects completed users away from role onboarding", async () => {
    getToken.mockResolvedValue({ needsRole: false });

    const response = await middleware(request("/uz/onboarding/role"));

    expect(response?.status).toBe(307);
    expect(response?.headers.get("location")).toContain("/uz/app");
  });
});

describe("admin route protection", () => {
  it("redirects unauthenticated users to sign-in", async () => {
    getToken.mockResolvedValue(null);

    const response = await middleware(request("/en/admin"));

    expect(response?.headers.get("location")).toContain("/en/login");
  });

  it("redirects authenticated non-admins away from admin routes", async () => {
    getToken.mockResolvedValue({ needsRole: false, role: "tadbirkor" });

    const response = await middleware(request("/ru/admin"));

    expect(response?.headers.get("location")).toContain("/ru/app");
  });

  it("allows administrators through", async () => {
    getToken.mockResolvedValue({ needsRole: false, role: "admin" });

    const response = await middleware(request("/uz/admin"));

    expect(response?.status).toBe(200);
<<<<<<< HEAD
    expect(i18nHandler).toHaveBeenCalledOnce();
=======
    expect(response?.headers.get("x-middleware-request-x-next-intl-locale")).toBe(
      "uz"
    );
>>>>>>> loop/work
  });
});

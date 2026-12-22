import { render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { session, replace } = vi.hoisted(() => ({
  session: {
    status: "loading" as string,
    data: {
      needsRole: false,
      accessToken: "owner-token",
      user: { role: "tadbirkor" as string }
    }
  },
  replace: vi.fn()
}));

vi.mock("next-auth/react", () => ({
  useSession: () => session
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace })
}));

import AppIndex from "./page";

describe("localized app index", () => {
  beforeEach(() => {
    session.status = "loading";
    session.data = {
      needsRole: false,
      accessToken: "owner-token",
      user: { role: "tadbirkor" }
    };
    replace.mockClear();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(Response.json([{ id: "biz-1" }]))
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("waits for the session before redirecting", () => {
    render(<AppIndex params={{ locale: "uz" }} />);

    expect(replace).not.toHaveBeenCalled();
  });

  it("sends a new OAuth account to onboarding", async () => {
    session.status = "authenticated";
    session.data.needsRole = true;

    render(<AppIndex params={{ locale: "ru" }} />);

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/ru/onboarding/role");
    });
  });

  it("sends a new owner without businesses to business onboarding", async () => {
    session.status = "authenticated";
    session.data.user.role = "tadbirkor";
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json([])));

    render(<AppIndex params={{ locale: "uz" }} />);

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/uz/onboarding/business");
    });
  });

  it("sends returning owners to their workspace", async () => {
    session.status = "authenticated";
    session.data.user.role = "tadbirkor";
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(Response.json([{ id: "biz-1" }]))
    );

    render(<AppIndex params={{ locale: "en" }} />);

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/en/app/home");
    });
  });

  it("sends other sessions to the localized app landing", async () => {
    session.status = "unauthenticated";

    render(<AppIndex params={{ locale: "en" }} />);

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/en/app/finadvisor");
    });
  });

  it.each([
    ["tadbirkor", "/en/app/home"],
    ["buxgalter", "/en/accounting"],
    ["investor", "/en/investors"],
    ["admin", "/en/admin"]
  ])("routes authenticated %s users to their workspace", async (role, destination) => {
    session.status = "authenticated";
    session.data.user.role = role;

    render(<AppIndex params={{ locale: "en" }} />);

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith(destination);
    });
  });
});

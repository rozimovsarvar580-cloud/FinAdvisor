import { render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { session, replace } = vi.hoisted(() => ({
  session: {
    status: "loading" as string,
<<<<<<< HEAD
    data: { needsRole: false }
=======
    data: { needsRole: false, user: { role: "tadbirkor" as string } }
>>>>>>> loop/work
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
<<<<<<< HEAD
    session.data = { needsRole: false };
=======
    session.data = { needsRole: false, user: { role: "tadbirkor" } };
>>>>>>> loop/work
    replace.mockClear();
  });

  it("waits for the session before redirecting", () => {
    render(<AppIndex params={{ locale: "uz" }} />);

    expect(replace).not.toHaveBeenCalled();
  });

  it("sends a new OAuth account to onboarding", async () => {
    session.status = "authenticated";
<<<<<<< HEAD
    session.data = { needsRole: true };
=======
    session.data.needsRole = true;
>>>>>>> loop/work

    render(<AppIndex params={{ locale: "ru" }} />);

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/ru/onboarding/role");
    });
  });

  it("sends other sessions to the localized app landing", async () => {
    session.status = "unauthenticated";

    render(<AppIndex params={{ locale: "en" }} />);

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/en/app/finadvisor");
    });
  });
<<<<<<< HEAD
=======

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
>>>>>>> loop/work
});

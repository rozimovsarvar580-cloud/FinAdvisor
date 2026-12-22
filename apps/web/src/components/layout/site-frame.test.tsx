import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ pathname: "/en/app/finadvisor" }));

vi.mock("next/navigation", () => ({
  usePathname: () => mocks.pathname
}));
vi.mock("next-auth/react", () => ({
  useSession: () => ({ data: null, status: "unauthenticated" })
}));
vi.mock("@/components/layout/header", () => ({
  Header: () => <header>header</header>
}));
vi.mock("@/components/layout/footer", () => ({
  Footer: () => <footer>footer</footer>
}));

import { SiteFrame } from "./site-frame";

describe("SiteFrame", () => {
  it("reserves the sidebar width for product routes", () => {
    mocks.pathname = "/en/desktop-agent";

    render(
      <SiteFrame>
        <p>Product page</p>
      </SiteFrame>
    );

    expect(screen.getByText("Product page").parentElement?.className).toContain(
      "lg:ml-60"
    );
    expect(screen.getByRole("banner")).toBeDefined();
    expect(screen.getByRole("contentinfo")).toBeDefined();
  });

  it("keeps public pages full-width", () => {
    mocks.pathname = "/en/pricing";

    render(
      <SiteFrame>
        <p>Public page</p>
      </SiteFrame>
    );

    expect(screen.getByText("Public page").parentElement?.className).toBe("");
  });
});

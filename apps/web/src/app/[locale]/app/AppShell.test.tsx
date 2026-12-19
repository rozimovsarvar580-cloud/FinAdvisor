import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import AppShell from "./AppShell";

describe("application shell", () => {
  it("keeps the workspace content in a responsive page container", () => {
    render(
      <AppShell locale="uz">
        <p>Workspace content</p>
      </AppShell>
    );

    expect(screen.getByText("Workspace content")).toBeDefined();
    expect(document.querySelector(".app-shell")?.className).toContain(
      "max-w-7xl"
    );
    expect(document.querySelector(".app-shell")?.className).toContain(
      "max-[240px]:px-2"
    );
    expect(document.querySelector("#app-sidebar")).toBeNull();
  });
});

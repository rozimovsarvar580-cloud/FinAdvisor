import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  pathname: "/en/app/finadvisor",
  replace: vi.fn(),
  session: {
    accessToken: "test-token",
    user: { id: "workspace-user", role: "tadbirkor" }
  }
}));

vi.mock("next/navigation", () => ({
  usePathname: () => mocks.pathname
}));

vi.mock("next-auth/react", () => ({
  signOut: vi.fn(),
  useSession: () => ({ data: mocks.session, status: "authenticated" })
}));

vi.mock("next-intl", () => ({
  useLocale: () => "en",
  useTranslations: () => (key: string) => key
}));

vi.mock("@/i18n/navigation", () => ({
  useRouter: () => ({ replace: mocks.replace }),
  Link: ({
    children,
    href,
    ...props
  }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
    <a href={href} {...props}>
      {children}
    </a>
  )
}));

vi.mock("../layout/locale-switcher", () => ({
  LocaleSwitcher: () => <div>Locale</div>
}));

vi.mock("../layout/theme-toggle", () => ({
  ThemeToggle: () => <button type="button">Theme</button>
}));

vi.mock("../ui/button", () => ({
  Button: ({
    children,
    loading: _loading,
    ...props
  }: React.ButtonHTMLAttributes<HTMLButtonElement> & {
    loading?: boolean;
    size?: string;
    variant?: string;
  }) => <button {...props}>{children}</button>
}));

vi.mock("../ui/icon", () => ({
  Icon: () => null
}));

import {
  useWorkspace,
  WorkspaceProvider
} from "./workspace-context";
import { Header } from "../layout/header";

function WorkspaceStatus() {
  const {
    businesses,
    selectedBusiness,
    selectBusiness,
    aiStatus,
    isLoadingBusinesses
  } = useWorkspace();
  return (
    <div>
      {isLoadingBusinesses ? <span>Loading businesses</span> : null}
      <p data-testid="selected-business">{selectedBusiness?.name ?? "None"}</p>
      <p data-testid="ai-model">{aiStatus?.model ?? "No status"}</p>
      {businesses.map((business) => (
        <button
          key={business.id}
          onClick={() => selectBusiness(business.id)}
          type="button"
        >
          Select {business.name}
        </button>
      ))}
    </div>
  );
}

const businesses = [
  {
    id: "business-a",
    name: "Bakery",
    sector_id: "retail_shop",
    stage: "idea",
    location: "Tashkent",
    currency: "UZS"
  },
  {
    id: "business-b",
    name: "Cafe",
    sector_id: "restaurant_cafe",
    stage: "running",
    location: "Samarkand",
    currency: "UZS"
  }
];

function mockWorkspaceFetch() {
  let currentBusinesses = businesses.map((business) => ({ ...business }));
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url === "/api/businesses") {
      if (init?.method === "POST") {
        const payload = JSON.parse(String(init.body)) as {
          name: string;
          sector_id: string;
          stage: "idea" | "running";
        };
        const created = {
          id: "business-new",
          name: payload.name,
          sector_id: payload.sector_id,
          stage: payload.stage,
          location: "",
          currency: "UZS"
        };
        currentBusinesses = [...currentBusinesses, created];
        return Promise.resolve(Response.json(created, { status: 201 }));
      }
      return Promise.resolve(Response.json(currentBusinesses));
    }
    if (url.startsWith("/api/businesses/")) {
      const businessId = decodeURIComponent(url.split("/").pop() ?? "");
      const business = currentBusinesses.find((item) => item.id === businessId);
      if (!business) return Promise.resolve(Response.json({}, { status: 404 }));
      if (init?.method === "PATCH") {
        const payload = JSON.parse(String(init.body)) as { name: string };
        business.name = payload.name;
        return Promise.resolve(Response.json(business));
      }
      if (init?.method === "POST") {
        currentBusinesses = currentBusinesses.filter(
          (item) => item.id !== businessId
        );
        return Promise.resolve(Response.json({ ...business, archived_at: "now" }));
      }
    }
    if (url === "/api/sectors") {
      return Promise.resolve(
        Response.json([
          {
            id: "restaurant_cafe",
            names: { en: "Restaurant or cafe" }
          },
          {
            id: "generic_other",
            names: { en: "Other business" }
          }
        ])
      );
    }
    if (url === "/api/ai/status") {
      return Promise.resolve(
        Response.json({
          connected: true,
          provider: "gemini",
          model: "configured-model"
        })
      );
    }
    return Promise.reject(new Error("Unexpected request"));
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("workspace shell state", () => {
  beforeEach(() => {
    localStorage.clear();
    mocks.pathname = "/en/app/finadvisor";
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it("loads businesses and live AI state, and persists the selected business", async () => {
    const fetchMock = mockWorkspaceFetch();
    render(
      <WorkspaceProvider>
        <WorkspaceStatus />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("selected-business").textContent).toBe("Bakery");
      expect(screen.getByTestId("ai-model").textContent).toBe(
        "configured-model"
      );
    });
    fireEvent.click(screen.getByRole("button", { name: "Select Cafe" }));

    expect(screen.getByTestId("selected-business").textContent).toBe("Cafe");
    expect(
      localStorage.getItem(
        "finadvisor.workspace.selected-business.v1.workspace-user"
      )
    ).toBe("business-b");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/businesses",
      expect.objectContaining({ cache: "no-store" })
    );
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/ai/status",
      expect.objectContaining({ cache: "no-store" })
    );
  });

  it("restores a previously selected business on reload", async () => {
    localStorage.setItem(
      "finadvisor.workspace.selected-business.v1.workspace-user",
      "business-b"
    );
    mockWorkspaceFetch();

    render(
      <WorkspaceProvider>
        <WorkspaceStatus />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("selected-business").textContent).toBe("Cafe");
    });
  });

  it("renders the business sidebar and mobile navigation drawer", async () => {
    mockWorkspaceFetch();
    render(
      <WorkspaceProvider>
        <Header />
        <WorkspaceStatus />
      </WorkspaceProvider>
    );

    expect(await screen.findByRole("link", { name: "tabs.finadvisor" })).toBeDefined();
    expect(screen.getByRole("link", { name: "dashboard" })).toBeDefined();
    expect(screen.getByRole("link", { name: "history" })).toBeDefined();
    expect(await screen.findByRole("button", { name: "Bakery" })).toBeDefined();
    expect(screen.getByRole("link", { name: "notifications" })).toBeDefined();
    expect(screen.getByRole("link", { name: "help" })).toBeDefined();

    fireEvent.click(screen.getByTestId("workspace-menu-toggle"));
    expect(screen.getByTestId("workspace-mobile-drawer")).toBeDefined();
  });

  it("adds a business from the sidebar dialog and selects it", async () => {
    mockWorkspaceFetch();
    render(
      <WorkspaceProvider>
        <Header />
        <WorkspaceStatus />
      </WorkspaceProvider>
    );

    fireEvent.click(await screen.findByRole("button", { name: "addBusiness" }));
    fireEvent.change(await screen.findByLabelText("businessName"), {
      target: { value: "New cafe" }
    });
    fireEvent.click(
      screen.getByRole("radio", { name: "Restaurant or cafe" })
    );
    fireEvent.click(screen.getByRole("button", { name: "addDialogSubmit" }));

    await waitFor(() => {
      expect(screen.getByTestId("selected-business").textContent).toBe(
        "New cafe"
      );
    });
    expect(
      localStorage.getItem(
        "finadvisor.workspace.selected-business.v1.workspace-user"
      )
    ).toBe("business-new");
  });

  it("renames and archives a business from its sidebar item menu", async () => {
    mockWorkspaceFetch();
    render(
      <WorkspaceProvider>
        <Header />
        <WorkspaceStatus />
      </WorkspaceProvider>
    );

    const actionButtons = await screen.findAllByRole("button", {
      name: "businessActions"
    });
    fireEvent.click(actionButtons[0]);
    fireEvent.click(screen.getByRole("menuitem", { name: "renameBusiness" }));
    fireEvent.change(screen.getByLabelText("businessNameField"), {
      target: { value: "Updated bakery" }
    });
    fireEvent.click(screen.getByRole("button", { name: "saveBusiness" }));

    await waitFor(() => {
      expect(screen.getByTestId("selected-business").textContent).toBe(
        "Updated bakery"
      );
    });
    const updatedActions = await screen.findAllByRole("button", {
      name: "businessActions"
    });
    fireEvent.click(updatedActions[0]);
    fireEvent.click(screen.getByRole("menuitem", { name: "archiveBusiness" }));
    fireEvent.click(screen.getByRole("button", { name: "confirmArchive" }));

    await waitFor(() => {
      expect(screen.getByTestId("selected-business").textContent).toBe("Cafe");
    });
  });
});

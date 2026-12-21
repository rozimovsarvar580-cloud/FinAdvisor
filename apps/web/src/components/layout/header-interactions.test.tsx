import { fireEvent, render, screen, within } from "@testing-library/react";
import { act } from "react";
import { hydrateRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  pathname: "/pricing",
  replace: vi.fn(),
  session: {
    status: "unauthenticated",
    data: null as
      | {
          accessToken?: string;
          user: {
            name?: string | null;
            email?: string | null;
            role?: "tadbirkor" | "buxgalter" | "investor" | "admin";
          };
        }
      | null
  },
  signOut: vi.fn(),
  resolvedTheme: "light" as string | undefined,
  setTheme: vi.fn()
}));

vi.mock("next-intl", () => ({
  useLocale: () => "en",
  useTranslations: (namespace: string) => (key: string) => `${namespace}:${key}`
}));

vi.mock("next-auth/react", () => ({
  useSession: () => mocks.session,
  signOut: mocks.signOut
}));

vi.mock("next-themes", () => ({
  useTheme: () => ({
    resolvedTheme: mocks.resolvedTheme,
    setTheme: mocks.setTheme
  })
}));

vi.mock("next/navigation", () => ({
  usePathname: () => mocks.pathname
}));

vi.mock("@/i18n/navigation", async () => {
  const React = await import("react");

  return {
    Link: ({
      href,
      onClick,
      ...props
    }: {
      href: string;
      onClick?: React.MouseEventHandler<HTMLAnchorElement>;
      [key: string]: unknown;
    }) =>
      React.createElement("a", {
        href,
        ...props,
        onClick: (event: React.MouseEvent<HTMLAnchorElement>) => {
          onClick?.(event);
          event.preventDefault();
        }
      } as React.AnchorHTMLAttributes<HTMLAnchorElement>),
    usePathname: () => mocks.pathname,
    useRouter: () => ({ replace: mocks.replace })
  };
});

import { Header } from "@/components/layout/header";
import { Footer } from "@/components/layout/footer";
import { LocaleSwitcher } from "@/components/layout/locale-switcher";
import { ThemeToggle } from "@/components/layout/theme-toggle";

describe("header interactions", () => {
  beforeEach(() => {
    mocks.pathname = "/pricing";
    mocks.replace.mockReset();
    mocks.session.status = "unauthenticated";
    mocks.session.data = null;
    mocks.signOut.mockReset();
    mocks.setTheme.mockReset();
    mocks.resolvedTheme = "light";
    Object.defineProperty(window, "scrollY", { configurable: true, value: 0 });
    Object.defineProperty(window, "innerHeight", { configurable: true, value: 768 });
    Object.defineProperty(document.documentElement, "scrollHeight", {
      configurable: true,
      value: 768
    });
  });

  it("omits public navigation on product routes", () => {
    mocks.pathname = "/uz/app/home";

    render(<Header />);

    expect(screen.queryByTestId("scroll-progress")).toBeNull();
    expect(
      screen.queryByRole("navigation", { name: "nav:primaryNavigation" })
    ).toBeNull();
    expect(
      screen.getByRole("navigation", { name: "nav:productNavigation" })
    ).toBeDefined();
    expect(
      screen
        .getAllByRole("link", { name: "finadvisor:tabs.finadvisor" })
        .some((link) => link.getAttribute("href") === "/app/finadvisor")
    ).toBe(true);
    expect(
      screen
        .getAllByRole("link", { name: "finadvisor:tabs.desktopAgent" })
        .some((link) => link.getAttribute("href") === "/desktop-agent")
    ).toBe(true);
    expect(screen.queryByRole("button", { name: "nav:tools" })).toBeNull();
    expect(document.querySelector("header")?.className).toContain(
      "max-[240px]:h-12"
    );
  });

  it("keeps public navigation available on marketing routes", () => {
    render(<Header />);

    expect(
      screen.getByRole("navigation", { name: "nav:primaryNavigation" })
    ).toBeDefined();
  });

  it("keeps the compact footer on product routes", () => {
    mocks.pathname = "/en/app/finadvisor";

    render(<Footer />);

    expect(screen.getByRole("contentinfo").textContent).toContain(
      "common:disclaimer"
    );
  });

  it("uses the product header on calculator and dashboard routes", () => {
    mocks.pathname = "/uz/calculators/startup-cost";
    const calculatorView = render(<Header />);

    expect(
      screen.getByRole("navigation", { name: "nav:productNavigation" })
    ).toBeDefined();
    expect(screen.queryByRole("navigation", { name: "nav:primaryNavigation" })).toBeNull();
    calculatorView.unmount();

    mocks.pathname = "/uz/dashboard/settings";
    render(<Header />);
    expect(
      screen.getByRole("navigation", { name: "nav:productNavigation" })
    ).toBeDefined();
  });

  it("shows only the FinAdvisor and Desktop Agent workspace links", () => {
    mocks.pathname = "/en/app/finadvisor";

    render(<Header />);

    const navigation = screen.getByRole("navigation", {
      name: "nav:productNavigation"
    });
    expect(
      within(navigation).getByRole("link", {
        name: "finadvisor:tabs.finadvisor"
      })
    ).toBeDefined();
    expect(
      within(navigation).getByRole("link", {
        name: "finadvisor:tabs.desktopAgent"
      })
    ).toBeDefined();
    expect(screen.queryByTestId("mobile-menu-toggle")).toBeNull();
    expect(screen.getByTestId("theme-toggle")).toBeDefined();
  });

  it("keeps language, theme, tariff, and account controls in their requested bars", () => {
    mocks.pathname = "/en/app/finadvisor";
    mocks.session.status = "authenticated";
    mocks.session.data = {
      accessToken: "test-token",
      user: { name: "Shoxrux", email: "owner@example.test", role: "tadbirkor" }
    };

    render(<Header />);

    expect(screen.getByRole("combobox", { name: "common:language" })).toBeDefined();
    expect(screen.getByTestId("theme-toggle")).toBeDefined();
    expect(
      screen.getByRole("link", { name: "finadvisor:workspace.upgrade" }).getAttribute("href")
    ).toBe("/app/billing");
    const accountButton = screen.getByRole("button", { name: "nav:account" });
    expect(accountButton.textContent).toContain("Shoxrux");
    fireEvent.click(accountButton);
    expect(
      screen.getByRole("region", { name: "nav:accountNavigation" })
    ).toBeDefined();
  });

  it("opens the tools menu with dedicated links on click", () => {
    render(<Header />);

    const toggle = screen.getByRole("button", { name: "nav:tools" });
    fireEvent.click(toggle);

    expect(toggle.getAttribute("aria-expanded")).toBe("true");
    const toolsMenu = screen.getByRole("navigation", {
      name: "nav:toolsNavigation"
    });
    const expectedLinks = [
      ["finadvisor:tabs.finadvisor", "/app/finadvisor"],
      ["finadvisor:tabs.desktopAgent", "/desktop-agent"]
    ] as const;
    for (const [label, href] of expectedLinks) {
      expect(
        within(toolsMenu).getByRole("link", { name: label }).getAttribute("href")
      ).toBe(href);
    }
    expect(
      within(toolsMenu).queryByRole("link", {
        name: "finadvisor:tabs.businessPlan"
      })
    ).toBeNull();
  });

  it("opens the tools menu on hover", () => {
    render(<Header />);

    fireEvent.mouseEnter(screen.getByTestId("tools-menu-toggle"));

    expect(
      screen.getByRole("navigation", { name: "nav:toolsNavigation" })
    ).toBeDefined();
  });

  it("closes the tools menu with Escape and returns focus to its toggle", () => {
    render(<Header />);

    const toggle = screen.getByRole("button", { name: "nav:tools" });
    fireEvent.click(toggle);
    fireEvent.keyDown(window, { key: "Escape" });

    expect(screen.queryByTestId("tools-menu")).toBeNull();
    expect(document.activeElement).toBe(toggle);
  });

  it("shows account details and settings from the circular profile control", () => {
    mocks.session.status = "authenticated";
    mocks.session.data = {
      accessToken: "session-token",
      user: {
        name: "Test User",
        email: "test@example.com",
        role: "tadbirkor"
      }
    };

    render(<Header />);

    const toggle = screen.getByRole("button", { name: "nav:account" });
    expect(toggle.textContent).toBe("T");
    fireEvent.click(toggle);

    const menu = screen.getByRole("region", {
      name: "nav:accountNavigation"
    });
    expect(within(menu).getByText("test@example.com")).toBeDefined();
    expect(within(menu).getByText("auth.roles:tadbirkor")).toBeDefined();
    expect(
      within(menu).getByRole("link", { name: "nav:profile" }).getAttribute("href")
    ).toBe("/dashboard/settings");
  });

  it("keeps the legal disclaimer and policy links in a compact product footer", () => {
    mocks.pathname = "/uz/app/home";

    render(<Footer />);

    expect(screen.getByRole("contentinfo").textContent).toContain(
      "common:disclaimer"
    );
    expect(
      screen.getByRole("link", { name: "common.footer:terms" }).getAttribute("href")
    ).toBe("/terms");
    expect(
      screen.getByRole("link", { name: "common.footer:privacy" }).getAttribute("href")
    ).toBe("/privacy");
  });

  afterEach(() => {
    vi.useRealTimers();
    document.documentElement.classList.remove("theme-transition");
  });

  it("gives navigation links an animated hover and keyboard-focus underline", () => {
    render(<Header />);

    const menuToggle = screen.getByRole("button", { name: "nav:openMenu" });
    expect(menuToggle.querySelector("svg")?.getAttribute("aria-hidden")).toBe(
      "true"
    );
    const primaryNavigation = screen.getByRole("navigation", {
      name: "nav:primaryNavigation"
    });
    const pricingLink = screen.getByRole("link", { name: "nav:pricing" });
    const businessLink = screen.getByRole("link", { name: "nav:business" });
    expect(primaryNavigation.contains(pricingLink)).toBe(true);
    expect(businessLink.getAttribute("href")).toBe("/business");
    expect(pricingLink.className).toContain("after:scale-x-0");
    expect(pricingLink.className).toContain("hover:after:scale-x-100");
    expect(pricingLink.className).toContain("focus-visible:after:scale-x-100");
    expect(pricingLink.className).toContain("focus-visible:ring-2");

    fireEvent.click(menuToggle);
    expect(menuToggle.getAttribute("aria-expanded")).toBe("true");
    expect(menuToggle.querySelector("svg")).not.toBeNull();
    expect(menuToggle.getAttribute("aria-controls")).toBe("mobile-navigation");
    const mobileNavigation = screen.getByRole("navigation", {
      name: "nav:mobileNavigation"
    });
    expect(
      within(mobileNavigation).getByRole("link", { name: "nav:features" }).className
    ).toContain("focus-visible:after:scale-x-100");
    expect(mobileNavigation).toBeTruthy();

    fireEvent.click(
      within(mobileNavigation).getByRole("link", { name: "nav:pricing" })
    );
    expect(screen.queryByRole("navigation", { name: "nav:mobileNavigation" })).toBeNull();
    expect(menuToggle.getAttribute("aria-expanded")).toBe("false");
  });

  it("closes the mobile menu with Escape and returns focus to its toggle", () => {
    render(<Header />);

    const menuToggle = screen.getByRole("button", { name: "nav:openMenu" });
    fireEvent.click(menuToggle);
    fireEvent.keyDown(window, { key: "Escape" });

    expect(screen.queryByRole("navigation", { name: "nav:mobileNavigation" })).toBeNull();
    expect(menuToggle.getAttribute("aria-expanded")).toBe("false");
    expect(document.activeElement).toBe(menuToggle);
  });

  it("updates the sticky header and scroll progress as the page scrolls", () => {
    Object.defineProperty(window, "scrollY", { configurable: true, value: 0 });
    Object.defineProperty(window, "innerHeight", { configurable: true, value: 200 });
    Object.defineProperty(document.documentElement, "scrollHeight", {
      configurable: true,
      value: 1000
    });

    render(<Header />);

    const header = document.querySelector("header");
    const progress = screen.getByTestId("scroll-progress").firstElementChild;
    expect(header?.className).not.toContain("backdrop-blur-xl");
    expect((progress as HTMLElement).style.width).toBe("0%");

    Object.defineProperty(window, "scrollY", { configurable: true, value: 400 });
    fireEvent.scroll(window);
    expect(header?.className).toContain("backdrop-blur-xl");
    expect((progress as HTMLElement).style.width).toBe("50%");

    Object.defineProperty(window, "scrollY", { configurable: true, value: 900 });
    fireEvent.scroll(window);
    expect((progress as HTMLElement).style.width).toBe("100%");
  });

  it("uses translated labels and routes locale changes through navigation", () => {
    render(<LocaleSwitcher />);

    const select = screen.getByRole("combobox", {
      name: "common:language"
    }) as HTMLSelectElement;
    expect(select.className).toContain("hover:border-primary/60");
    expect(select.className).toContain("focus-visible:ring-2");

    fireEvent.change(select, { target: { value: "ru" } });
    expect(mocks.replace).toHaveBeenCalledWith("/pricing", { locale: "ru" });
  });

  it("toggles the theme from an accessible, focusable button", () => {
    vi.useFakeTimers();
    const { rerender } = render(<ThemeToggle />);

    const toggle = screen.getByRole("button", {
      name: "common:theme"
    }) as HTMLButtonElement;
    expect(toggle.getAttribute("aria-pressed")).toBe("false");
    expect(toggle.querySelector("svg")?.getAttribute("aria-hidden")).toBe("true");
    expect(toggle.className).toContain("hover:bg-primary/10");
    expect(toggle.className).toContain("focus-visible:ring-2");
    expect(toggle.disabled).toBe(false);

    fireEvent.click(toggle);
    expect(mocks.setTheme).toHaveBeenCalledWith("dark");
    expect(document.documentElement.classList.contains("theme-transition")).toBe(true);

    vi.advanceTimersByTime(300);
    expect(document.documentElement.classList.contains("theme-transition")).toBe(false);

    mocks.resolvedTheme = "dark";
    rerender(<ThemeToggle />);
    expect(toggle.querySelector("svg")).not.toBeNull();
    fireEvent.click(toggle);
    expect(mocks.setTheme).toHaveBeenLastCalledWith("light");
    expect(document.documentElement.classList.contains("theme-transition")).toBe(true);
    vi.advanceTimersByTime(300);
  });

  it("hydrates consistently when the saved theme is dark", async () => {
    mocks.resolvedTheme = undefined;
    const markup = renderToString(<ThemeToggle />);
    const container = document.createElement("div");
    container.innerHTML = markup;
    document.body.append(container);

    mocks.resolvedTheme = "dark";
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
    let root: ReturnType<typeof hydrateRoot> | undefined;
    try {
      await act(async () => {
        root = hydrateRoot(container, <ThemeToggle />);
      });

      expect(consoleError.mock.calls.flat().join(" ")).not.toMatch(
        /did not match|hydration failed|server rendered/i
      );
      expect(
        screen
          .getByRole("button", { name: "common:theme" })
          .getAttribute("aria-pressed")
      ).toBe("true");
    } finally {
      if (root) await act(async () => root?.unmount());
      container.remove();
      consoleError.mockRestore();
    }
  });
});

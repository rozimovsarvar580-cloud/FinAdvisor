import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";

const { session, replace } = vi.hoisted(() => ({
  session: {
    status: "authenticated" as string,
    data: {
      accessToken: "owner-token",
      user: { role: "tadbirkor" as string }
    }
  },
  replace: vi.fn()
}));

vi.mock("next-auth/react", () => ({
  useSession: () => session
}));

vi.mock("@/i18n/navigation", () => ({
  Link: ({
    children,
    href,
    ...props
  }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
  useRouter: () => ({ replace })
}));

import { AddBusinessDialog } from "./add-business-dialog";

const sectors = [
  {
    id: "restaurant_cafe",
    names: { en: "Restaurant or cafe" }
  },
  {
    id: "generic_other",
    names: { en: "Other business" }
  }
];

function renderDialog({
  open = true,
  onClose = vi.fn(),
  onCreated = vi.fn()
}: {
  open?: boolean;
  onClose?: () => void;
  onCreated?: (businessIds: string[]) => void;
} = {}) {
  return {
    onClose,
    onCreated,
    ...render(
      <NextIntlClientProvider
        locale="en"
        messages={enMessages as unknown as AbstractIntlMessages}
      >
        <AddBusinessDialog
          onClose={onClose}
          onCreated={onCreated}
          open={open}
        />
      </NextIntlClientProvider>
    )
  };
}

beforeEach(() => {
  session.status = "authenticated";
  session.data = {
    accessToken: "owner-token",
    user: { role: "tadbirkor" }
  };
  replace.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("add business dialog", () => {
  it("does not render when closed", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    renderDialog({ open: false });

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("uses the onboarding form and returns the created business ID", async () => {
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        if (String(input) === "/api/sectors") {
          return Response.json(sectors);
        }
        if (String(input) === "/api/businesses" && init?.method === "POST") {
          return Response.json({ id: "biz-2" }, { status: 201 });
        }
        throw new Error(`Unexpected request: ${String(input)}`);
      }
    );
    vi.stubGlobal("fetch", fetchMock);
    const { onCreated } = renderDialog();

    expect(
      await screen.findByRole("heading", { name: "Add a business" })
    ).toBeTruthy();
    fireEvent.change(await screen.findByLabelText("Business name"), {
      target: { value: "Cafe" }
    });
    fireEvent.click(
      screen.getByRole("radio", { name: "Restaurant or cafe" })
    );
    fireEvent.click(screen.getByRole("button", { name: "Add business" }));

    await waitFor(() => {
      expect(onCreated).toHaveBeenCalledWith(["biz-2"]);
    });
    expect(replace).not.toHaveBeenCalled();
  });

  it("lets the owner close the dialog", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(Response.json(sectors))
    );
    const { onClose } = renderDialog();

    fireEvent.click(await screen.findByRole("button", { name: "Cancel" }));

    expect(onClose).toHaveBeenCalledOnce();
  });
});

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { AbstractIntlMessages } from "use-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import enMessages from "@/messages/en.json";
import ruMessages from "@/messages/ru.json";
import uzMessages from "@/messages/uz.json";

const { session, replace } = vi.hoisted(() => ({
  session: {
    status: "authenticated" as string,
    data: {
      accessToken: "owner-token",
      needsRole: false,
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

import { BusinessOnboarding } from "./business-onboarding";

const locales = {
  en: enMessages,
  ru: ruMessages,
  uz: uzMessages
} as const;
const sectors = [
  {
    id: "restaurant_cafe",
    names: {
      en: "Restaurant or cafe",
      ru: "Ресторан или кафе",
      uz: "Restoran yoki kafe"
    }
  },
  {
    id: "retail_shop",
    names: {
      en: "Retail shop",
      ru: "Розничный магазин",
      uz: "Chakana savdo do‘koni"
    }
  },
  {
    id: "generic_other",
    names: {
      en: "Other business",
      ru: "Другой бизнес",
      uz: "Boshqa biznes"
    }
  }
];

function renderOnboarding(locale: "en" | "ru" | "uz" = "en") {
  return render(
    <NextIntlClientProvider
      locale={locale}
      messages={locales[locale] as unknown as AbstractIntlMessages}
    >
      <BusinessOnboarding />
    </NextIntlClientProvider>
  );
}

function stubBusinessSetup(options?: {
  businesses?: unknown[];
  failCreate?: boolean;
  createStatus?: number;
}) {
  const fetchMock = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/businesses" && init?.method === "POST") {
        if (options?.createStatus) {
          return new Response(null, { status: options.createStatus });
        }
        return options?.failCreate
          ? new Response(null, { status: 500 })
          : Response.json({ id: "created-business" }, { status: 201 });
      }
      if (url === "/api/businesses") {
        return Response.json(options?.businesses ?? []);
      }
      if (url === "/api/sectors") return Response.json(sectors);
      throw new Error(`Unexpected request: ${url}`);
    }
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

beforeEach(() => {
  session.status = "authenticated";
  session.data = {
    accessToken: "owner-token",
    needsRole: false,
    user: { role: "tadbirkor" }
  };
  replace.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("business onboarding", () => {
  it.each([
    ["en", "Which businesses do you have or plan to make?"],
    ["ru", "Какие компании у вас уже есть или вы планируете создать?"],
    ["uz", "Qaysi bizneslaringiz bor yoki qaysilarini boshlamoqchisiz?"]
  ] as const)("renders in %s", async (locale, title) => {
    stubBusinessSetup();

    renderOnboarding(locale);

    expect(await screen.findByRole("heading", { name: title })).toBeTruthy();
  });

  it("creates several businesses with their chosen sectors, descriptions, and stages", async () => {
    const fetchMock = stubBusinessSetup();
    renderOnboarding();

    const names = await screen.findAllByLabelText("Business name");
    fireEvent.change(names[0], { target: { value: "Cafe" } });
    fireEvent.click(
      screen.getAllByRole("radio", { name: "Restaurant or cafe" })[0]
    );
    fireEvent.click(
      screen.getByRole("radio", { name: "I already have this business" })
    );
    fireEvent.click(screen.getByRole("button", { name: "Add another business" }));

    const updatedNames = screen.getAllByLabelText("Business name");
    fireEvent.change(updatedNames[1], { target: { value: "Studio" } });
    fireEvent.click(
      screen.getAllByRole("radio", { name: "Other business" })[1]
    );
    fireEvent.change(screen.getByLabelText("Describe your business"), {
      target: { value: "A design studio" }
    });
    fireEvent.click(
      screen.getByRole("button", { name: "Continue to FinAdvisor" })
    );

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/app/finadvisor");
    });
    const createRequests = fetchMock.mock.calls.filter(
      ([url, init]) => String(url) === "/api/businesses" && init?.method === "POST"
    );
    expect(createRequests).toHaveLength(2);
    expect(JSON.parse(String(createRequests[0][1]?.body))).toEqual({
      name: "Cafe",
      sector_id: "restaurant_cafe",
      stage: "running",
      short_description: null
    });
    expect(JSON.parse(String(createRequests[1][1]?.body))).toEqual({
      name: "Studio",
      sector_id: "generic_other",
      stage: "idea",
      short_description: "A design studio"
    });
  });

  it("filters sector cards and supports removing an added business", async () => {
    stubBusinessSetup();
    renderOnboarding();
    await screen.findByRole("heading", {
      name: "Which businesses do you have or plan to make?"
    });

    fireEvent.change(screen.getByPlaceholderText("Search business types"), {
      target: { value: "retail" }
    });
    expect(screen.getByRole("radio", { name: "Retail shop" })).toBeTruthy();
    expect(screen.queryByRole("radio", { name: "Restaurant or cafe" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Add another business" }));
    fireEvent.click(screen.getByRole("button", { name: "Remove business 2" }));

    expect(screen.getAllByLabelText("Business name")).toHaveLength(1);
  });

  it("skips returning owners who already have a business", async () => {
    const fetchMock = stubBusinessSetup({
      businesses: [{ id: "existing", archived_at: null }]
    });

    renderOnboarding();

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/app/finadvisor");
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("does not save when the API reports an error", async () => {
    stubBusinessSetup({ failCreate: true });
    renderOnboarding();

    const name = await screen.findByLabelText("Business name");
    fireEvent.change(name, { target: { value: "Cafe" } });
    fireEvent.click(
      screen.getByRole("radio", { name: "Restaurant or cafe" })
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Continue to FinAdvisor" })
    );

    expect((await screen.findByRole("alert")).textContent).toBe(
      "Your businesses could not be saved. Check the details and try again."
    );
    expect(replace).not.toHaveBeenCalled();
  });

  it("shows a localized upgrade path when the plan business limit is reached", async () => {
    stubBusinessSetup({ createStatus: 429 });
    renderOnboarding();

    fireEvent.change(await screen.findByLabelText("Business name"), {
      target: { value: "Cafe" }
    });
    fireEvent.click(
      screen.getByRole("radio", { name: "Restaurant or cafe" })
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Continue to FinAdvisor" })
    );

    expect((await screen.findByRole("alert")).textContent).toContain(
      "Your plan has reached its business limit."
    );
    expect(screen.getByRole("link", { name: "Upgrade plan" }).getAttribute("href"))
      .toBe("/app/billing");
  });

  it("sends non-owners out of owner onboarding", async () => {
    session.data.user.role = "investor";
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    renderOnboarding();

    await waitFor(() => expect(replace).toHaveBeenCalledWith("/app"));
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

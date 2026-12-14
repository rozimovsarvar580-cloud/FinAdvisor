import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import en from "@/messages/en.json";
import ru from "@/messages/ru.json";
import uz from "@/messages/uz.json";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  }
}));

import OfflinePage, { generateStaticParams } from "./page";

const locales = [
  ["en", en],
  ["ru", ru],
  ["uz", uz]
] as const;

describe("localized offline fallback", () => {
  it.each(locales)("renders offline content in %s", async (locale, messages) => {
    const page = await OfflinePage({ params: Promise.resolve({ locale }) });
    render(
      <NextIntlClientProvider
        locale={locale}
        messages={{ common: { pwa: messages.common.pwa } }}
      >
        {page}
      </NextIntlClientProvider>
    );

    expect(
      screen.getByRole("heading", {
        name: messages.common.pwa.offlineTitle
      })
    ).toBeTruthy();
    expect(screen.getByText(messages.common.pwa.offlineDescription)).toBeTruthy();
    expect(
      screen.getByRole("link", { name: messages.common.pwa.returnHome }).getAttribute("href")
    ).toBe(`/${locale}`);
    expect(generateStaticParams()).toEqual([
      { locale: "uz" },
      { locale: "ru" },
      { locale: "en" }
    ]);
  });

  it("rejects unsupported locales", async () => {
    await expect(
      OfflinePage({ params: Promise.resolve({ locale: "fr" }) })
    ).rejects.toThrow("NEXT_NOT_FOUND");
  });
});

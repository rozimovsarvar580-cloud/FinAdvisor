import { describe, expect, it } from "vitest";

import {
  formatDate,
  formatDateTime,
  formatMoney,
  formatNumber,
  formatPercent
} from "./format";

describe("formatMoney", () => {
  it("formats UZS with locale-specific grouping and currency labels", () => {
    expect(formatMoney("1000000.5", "UZS", "en")).toBe("UZS 1,000,000.5");
    expect(formatMoney("1000000.5", "UZS", "uz")).toContain("1 000 000,5");
    expect(formatMoney("1000000", "UZS", "uz")).toContain("soʻm");
  });

  it("keeps USD at two decimal places without converting through float", () => {
    expect(formatMoney("1234.5", "USD", "en")).toBe("$1,234.50");
    expect(formatMoney("12345678901234567890.12", "USD", "en")).toBe(
      "$12,345,678,901,234,567,890.12"
    );
    expect(formatMoney("1234.567", "UZS", "en")).toBe("UZS 1,234.57");
    expect(formatMoney("-0.505", "UZS", "en")).toBe("-UZS 0.51");
  });

  it("rejects non-decimal input instead of silently formatting a fallback", () => {
    expect(() => formatMoney("1e3", "USD", "en")).toThrow(TypeError);
  });
});

describe("formatNumber and formatPercent", () => {
  it("formats large decimals exactly for the selected locale", () => {
    expect(formatNumber("1000000.50", "ru")).toBe("1 000 000,5");
    expect(formatPercent("12.50", "ru")).toBe("12,5 %");
  });
});

describe("date formatting", () => {
  it("uses locale-sensitive date and date-time formats", () => {
    const date = "2026-03-05T13:04:00.000Z";
    expect(formatDate(date, "en")).toContain("Mar");
    expect(formatDate(date, "ru")).not.toBe(formatDate(date, "en"));
    expect(formatDateTime(date, "en")).toContain("2026");
  });

  it("rejects invalid dates", () => {
    expect(() => formatDate("not-a-date", "en")).toThrow(RangeError);
  });
});

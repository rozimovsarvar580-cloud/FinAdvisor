export type AppLocale = "uz" | "ru" | "en";
export type SupportedCurrency = "UZS" | "USD";

type DecimalParts = {
  integer: bigint;
  fraction: string;
  negative: boolean;
};

function supportedLocale(locale: string): AppLocale {
  if (locale !== "uz" && locale !== "ru" && locale !== "en") {
    throw new RangeError("Unsupported locale");
  }
  return locale;
}

function supportedCurrency(currency: string): SupportedCurrency {
  if (currency !== "UZS" && currency !== "USD") {
    throw new RangeError("Unsupported currency");
  }
  return currency;
}

function parseDecimal(
  value: string,
  maximumFractionDigits?: number
): DecimalParts {
  const match = /^([+-]?)(\d+)(?:\.(\d+))?$/.exec(value);
  if (!match) {
    throw new TypeError("A decimal string is required");
  }
  const [, sign, whole, rawFraction = ""] = match;
  let magnitude = BigInt(whole);
  let fraction = rawFraction;
  if (maximumFractionDigits !== undefined && fraction.length > maximumFractionDigits) {
    let fractionUnits = BigInt(
      fraction.slice(0, maximumFractionDigits).padEnd(maximumFractionDigits, "0") ||
        "0"
    );
    if (fraction[maximumFractionDigits] >= "5") {
      fractionUnits += BigInt(1);
    }
    const scale = BigInt(10) ** BigInt(maximumFractionDigits);
    if (fractionUnits >= scale) {
      magnitude += BigInt(1);
      fractionUnits -= scale;
    }
    fraction = fractionUnits.toString().padStart(maximumFractionDigits, "0");
  }
  const negative =
    sign === "-" && (magnitude !== BigInt(0) || /[1-9]/.test(fraction));
  return {
    integer: sign === "-" ? -magnitude : magnitude,
    fraction,
    negative
  };
}

function localizedDigits(value: string, locale: AppLocale): string {
  const formatter = new Intl.NumberFormat(locale, {
    maximumFractionDigits: 0,
    useGrouping: false
  });
  return Array.from(value, (digit) => formatter.format(BigInt(digit))).join("");
}

function formatExactDecimal(
  value: string,
  locale: AppLocale,
  formatter: Intl.NumberFormat,
  minimumFractionDigits = 0,
  maximumFractionDigits?: number
): string {
  const { integer, fraction, negative } = parseDecimal(
    value,
    maximumFractionDigits
  );
  const parts = formatter.formatToParts(integer);
  if (negative && integer === BigInt(0)) {
    const negativeParts = formatter.formatToParts(-BigInt(1));
    const sign = negativeParts.find((part) => part.type === "minusSign");
    const negativeIntegerIndex = negativeParts.findIndex(
      (part) => part.type === "integer"
    );
    const negativeCurrencyIndex = negativeParts.findIndex(
      (part) => part.type === "currency"
    );
    const currencyIndex = parts.findIndex((part) => part.type === "currency");
    const integerIndex = parts.findIndex((part) => part.type === "integer");
    const signIndex =
      negativeCurrencyIndex >= 0 && negativeCurrencyIndex < negativeIntegerIndex
        ? currencyIndex
        : integerIndex;
    if (sign && signIndex >= 0) parts.splice(signIndex, 0, sign);
  }
  const displayedFraction = fraction.replace(/0+$/, "").padEnd(
    minimumFractionDigits,
    "0"
  );

  if (!displayedFraction) {
    return parts.map((part) => part.value).join("");
  }

  let lastIntegerIndex = -1;
  for (let index = 0; index < parts.length; index += 1) {
    if (parts[index].type === "integer") lastIntegerIndex = index;
  }
  if (lastIntegerIndex < 0) {
    throw new RangeError("The locale formatter did not produce an integer part");
  }

  const decimalFormatter = new Intl.NumberFormat(locale, {
    maximumFractionDigits: 1,
    minimumFractionDigits: 1,
    useGrouping: false
  });
  const decimalSeparator = decimalFormatter
    .formatToParts(BigInt(1))
    .find((part) => part.type === "decimal")?.value;
  if (!decimalSeparator) {
    throw new RangeError("The locale formatter did not produce a decimal separator");
  }

  parts.splice(
    lastIntegerIndex + 1,
    0,
    { type: "decimal", value: decimalSeparator },
    { type: "fraction", value: localizedDigits(displayedFraction, locale) }
  );
  return parts.map((part) => part.value).join("");
}

export function formatNumber(value: string, locale: string): string {
  const validLocale = supportedLocale(locale);
  const formatter = new Intl.NumberFormat(validLocale, {
    maximumFractionDigits: 0
  });
  return formatExactDecimal(value, validLocale, formatter);
}

export function formatMoney(
  value: string,
  currency: string,
  locale: string
): string {
  const validCurrency = supportedCurrency(currency);
  const validLocale = supportedLocale(locale);
  const formatter = new Intl.NumberFormat(validLocale, {
    currency: validCurrency,
    currencyDisplay: "symbol",
    maximumFractionDigits: 0,
    minimumFractionDigits: 0,
    style: "currency"
  });
  return formatExactDecimal(
    value,
    validLocale,
    formatter,
    validCurrency === "USD" ? 2 : 0,
    2
  );
}

export function formatPercent(value: string, locale: string): string {
  const validLocale = supportedLocale(locale);
  const formatter = new Intl.NumberFormat(locale, {
    maximumFractionDigits: 0,
    style: "percent"
  });
  const parts = formatter.formatToParts(BigInt(0));
  let integerIndex = -1;
  for (let index = 0; index < parts.length; index += 1) {
    if (parts[index].type === "integer") integerIndex = index;
  }
  const prefix = parts.slice(0, parts.findIndex((part) => part.type === "integer"))
    .map((part) => part.value)
    .join("");
  const suffix = parts.slice(integerIndex + 1).map((part) => part.value).join("");
  return `${prefix}${formatNumber(value, validLocale)}${suffix}`;
}

function parseDate(value: string | Date): Date {
  const date = value instanceof Date ? new Date(value.getTime()) : new Date(value);
  if (Number.isNaN(date.getTime())) {
    throw new RangeError("A valid date is required");
  }
  return date;
}

export function formatDate(value: string | Date, locale: string): string {
  return new Intl.DateTimeFormat(supportedLocale(locale), { dateStyle: "medium" }).format(
    parseDate(value)
  );
}

export function formatDateTime(value: string | Date, locale: string): string {
  return new Intl.DateTimeFormat(supportedLocale(locale), {
    dateStyle: "medium",
    timeStyle: "short"
  }).format(parseDate(value));
}

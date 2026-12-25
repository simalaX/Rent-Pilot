// Amounts are integers in minor units everywhere. These helpers only convert at the edges:
// parseMinor turns user input into integers without floating-point arithmetic, and formatMoney
// is for display only.

const ZERO_DECIMAL = new Set(["JPY", "KRW", "VND", "XAF", "XOF", "RWF", "UGX"]);

export function minorUnitExponent(currency: string): number {
  return ZERO_DECIMAL.has(currency) ? 0 : 2;
}

export function formatMoney(amountMinor: number, currency: string, locale = "en-US"): string {
  const exponent = minorUnitExponent(currency);
  const value = amountMinor / Math.pow(10, exponent);
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency,
    minimumFractionDigits: exponent,
    maximumFractionDigits: exponent,
  }).format(value);
}

/** Parse "1500.50" (or "1500" for zero-decimal currencies) into minor units. Returns null if invalid. */
export function parseMinor(input: string, currency: string): number | null {
  const exponent = minorUnitExponent(currency);
  const text = input.trim().replace(/,/g, "");
  const pattern = exponent === 0 ? /^\d+$/ : /^\d+(\.\d{1,2})?$/;
  if (!pattern.test(text)) return null;
  const [whole, fraction = ""] = text.split(".");
  const paddedFraction = (fraction + "00").slice(0, exponent);
  const minor = Number(whole) * Math.pow(10, exponent) + Number(paddedFraction || "0");
  return Number.isSafeInteger(minor) && minor > 0 ? minor : null;
}

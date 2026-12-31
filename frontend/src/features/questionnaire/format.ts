/** An ISO 4217 code, e.g. "INR" (the questionnaire's currencies, or a plan's). */
type Currency = string;

/** ₹1,24,500 (lakh grouping for INR); other currencies in their usual symbol. No decimals. */
export function formatMoney(
  amount: number,
  currency: Currency = "INR",
): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  }).format(amount);
}

function utcDate(isoDate: string): Date {
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(year ?? 1970, (month ?? 1) - 1, day ?? 1));
}

/** "2027-02-13" → "Sat, 13 Feb" (design voice). Parsed as a calendar date, no time zone shift. */
export function formatDate(isoDate: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).format(utcDate(isoDate));
}

/** "2027-03" → "March 2027". */
export function formatMonth(yearMonth: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(utcDate(`${yearMonth}-01`));
}

/** Inclusive day count between two ISO dates: 13 Feb to 17 Feb is 5 days. */
export function daysBetween(startIso: string, endIso: string): number {
  return (
    Math.round(
      (utcDate(endIso).getTime() - utcDate(startIso).getTime()) / 86_400_000,
    ) + 1
  );
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${count} ${count === 1 ? one : many}`;
}

/** "07:30" → "7:30 am", "13:05" → "1:05 pm", "00:00" and "24:00" → "12:00 am" (design voice). */
export function formatClock(clock: string): string {
  const [hours = 0, minutes = 0] = clock.split(":").map(Number);
  const suffix = hours % 24 < 12 ? "am" : "pm";
  return `${hours % 12 || 12}:${String(minutes).padStart(2, "0")} ${suffix}`;
}

/** "₹200" for equal ends, otherwise "₹200 to ₹500". */
export function formatMoneyRange(
  low: number,
  high: number,
  currency: Currency = "INR",
): string {
  if (low === high) return formatMoney(low, currency);
  return `${formatMoney(low, currency)} to ${formatMoney(high, currency)}`;
}

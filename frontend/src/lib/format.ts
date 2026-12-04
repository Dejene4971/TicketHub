const API_BASE_URL =
  import.meta.env.VITE_API_URL || "http://localhost:8000/api";

const API_ORIGIN = API_BASE_URL.replace(/\/api\/?$/, "");

/**
 * Parse a decimal money string or integer/decimal number into exact integer cents (bigint)
 * without using IEEE-754 floating-point arithmetic.
 */
export function toCents(value: string | number | null | undefined): bigint | null {
  if (value === null || value === undefined) return null;
  const raw = String(value).trim();
  if (!raw) return null;

  const match = /^([+-])?(\d+)(?:\.(\d+))?$/.exec(raw);
  if (!match) return null;

  const sign = match[1] === "-" ? -1n : 1n;
  const whole = match[2];
  const fracRaw = match[3] ?? "";
  // Round half-up cleanly to 2 decimal places on digits if more than 2 decimals appear
  const padded = fracRaw.padEnd(3, "0");
  const baseFrac = BigInt(padded.slice(0, 2));
  const roundDigit = Number(padded[2] ?? "0");
  let cents = BigInt(whole) * 100n + baseFrac;
  if (roundDigit >= 5) {
    cents += 1n;
  }
  return sign * cents;
}

export function formatCents(cents: bigint): string {
  const negative = cents < 0n;
  const abs = negative ? -cents : cents;
  const whole = abs / 100n;
  const frac = (abs % 100n).toString().padStart(2, "0");
  const wholeFormatted = whole.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${negative ? "-" : ""}ETB ${wholeFormatted}.${frac}`;
}

export function formatMoney(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") {
    return "ETB 0.00";
  }
  const cents = toCents(value);
  if (cents === null) {
    return `ETB ${String(value)}`;
  }
  return formatCents(cents);
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("en-US", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatDateShort(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleDateString("en-US", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function toDatetimeLocalValue(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (n: number): string => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function resolveMediaUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }
  return `${API_ORIGIN}${path.startsWith("/") ? path : `/${path}`}`;
}

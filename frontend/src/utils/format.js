import { currentLocale, t } from "../i18n";

export function formatDuration(minutes) {
  if (minutes == null) return "—";
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h === 0) return t("format.min", { m });
  if (m === 0) return `${h}h`;
  return `${h}h ${m}m`;
}

// "30 days" / "1 year" / null (a one-off purchase has no period).
export function formatAccessPeriod(days) {
  if (days == null) return null;
  if (days === 365) return t("format.year");
  return t("format.days", { n: days });
}

export function formatPrice(price) {
  if (price == null) return "—";
  return new Intl.NumberFormat(currentLocale(), { style: "currency", currency: "EUR" }).format(price);
}

// 3725 -> "1:02:05", 95 -> "1:35": lesson lengths and player positions.
export function formatClock(totalSeconds) {
  const s = Math.max(0, Math.round(totalSeconds || 0));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
}

// "6:28" -> 388, "1:02:05" -> 3725, "12" -> 12 (seconds); null when it isn't a time.
export function parseClock(text) {
  const parts = String(text).trim().split(":");
  if (parts.length > 3 || parts.some((p) => !/^\d+$/.test(p))) return null;
  const nums = parts.map(Number);
  if (nums.length > 1 && nums.slice(1).some((n) => n > 59)) return null;
  return nums.reduce((total, n) => total * 60 + n, 0);
}

// The API sends UTC timestamps without a zone suffix; show them in the viewer's time.
export function formatDateTime(isoUtc) {
  return new Date(`${isoUtc}Z`).toLocaleString(currentLocale(), { dateStyle: "medium", timeStyle: "short" });
}

export function formatDay(isoUtc) {
  return new Date(`${isoUtc}Z`).toLocaleDateString(currentLocale(), { dateStyle: "medium" });
}

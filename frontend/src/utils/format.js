export function formatDuration(minutes) {
  if (minutes == null) return "—";
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h === 0) return `${m} min`;
  if (m === 0) return `${h}h`;
  return `${h}h ${m}m`;
}

// "30 days" / "1 year" / null (a one-off purchase has no period).
export function formatAccessPeriod(days) {
  if (days == null) return null;
  if (days === 365) return "1 year";
  return `${days} days`;
}

export function formatPrice(price) {
  if (price == null) return "—";
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "EUR" }).format(price);
}

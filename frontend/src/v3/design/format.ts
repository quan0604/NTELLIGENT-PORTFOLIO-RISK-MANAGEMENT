export function nf(value: number, digits = 2): string {
  return value.toLocaleString("vi-VN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function pct(value: number): string {
  const sign = value > 0 ? "+" : value < 0 ? "\u2212" : "";
  return `${sign}${nf(Math.abs(value), 2)}%`;
}

export function arrow(value: number): "\u25B2" | "\u25BC" {
  return value >= 0 ? "\u25B2" : "\u25BC";
}

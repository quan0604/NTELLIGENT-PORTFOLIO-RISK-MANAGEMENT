/** XSTC: cutoff mô phỏng của hợp đồng paper-order, không dùng cho sàn khác. */
export function paperSessionPreview(mic: string, now: Date, sessions: string[]): string | null {
  if (mic !== "XSTC" || !Number.isFinite(now.getTime()) || sessions.length === 0) return null;
  const parts = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Ho_Chi_Minh", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }).formatToParts(now);
  const value = (type: string) => parts.find((part) => part.type === type)?.value ?? "";
  const day = `${value("year")}-${value("month")}-${value("day")}`;
  const time = `${value("hour")}:${value("minute")}:${value("second")}`;
  const sorted = [...sessions].sort();
  if (time < "14:45:00" && sorted.includes(day)) return day;
  return sorted.find((session) => session > day) ?? null;
}

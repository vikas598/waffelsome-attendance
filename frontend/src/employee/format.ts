// Times come from the server and are shown in the company's time zone, whatever the phone says.

export function formatTime(moment: string, timeZone: string): string {
  return new Date(moment).toLocaleTimeString("en-IN", {
    hour: "numeric",
    minute: "2-digit",
    timeZone,
  });
}

/** A date written as YYYY-MM-DD, such as an attendance day. */
export function formatDay(day: string): string {
  return new Date(`${day}T00:00:00Z`).toLocaleDateString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  });
}

export function formatDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (hours === 0) return `${rest} min`;
  return rest === 0 ? `${hours} h` : `${hours} h ${rest} min`;
}

export function minutesBetween(from: string, to: string): number {
  return Math.max(0, Math.floor((Date.parse(to) - Date.parse(from)) / 60_000));
}

/** A moment with its date, for times that may fall after midnight. */
export function formatDateTime(moment: string, timeZone: string): string {
  return new Date(moment).toLocaleString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    timeZone,
  });
}

/** One day, or "from to to". */
export function formatRange(start: string, end: string): string {
  return start === end ? formatDay(start) : `${formatDay(start)} to ${formatDay(end)}`;
}

/** "2026-03-10" moved by -7 is "2026-03-03". */
export function addDays(day: string, days: number): string {
  return new Date(Date.parse(`${day}T00:00:00Z`) + days * 86_400_000).toISOString().slice(0, 10);
}

/** "2026-01" moved by -1 is "2025-12". */
export function shiftMonth(month: string, by: number): string {
  const [year, number] = month.split("-").map(Number);
  return new Date(Date.UTC(year, number - 1 + by, 1)).toISOString().slice(0, 7);
}

/** Every date of a month written as YYYY-MM. */
export function monthDates(month: string): string[] {
  const next = `${shiftMonth(month, 1)}-01`;
  const dates = [];
  for (let day = `${month}-01`; day < next; day = addDays(day, 1)) dates.push(day);
  return dates;
}

export function monthName(month: string): string {
  return new Date(`${month}-01T00:00:00Z`).toLocaleDateString("en-IN", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
}

const RUPEES = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });

export function formatMoney(amount: number): string {
  return RUPEES.format(amount);
}

/** Overtime less short time, in words: the two are shown separately as well. */
export function formatNet(minutes: number): string {
  if (minutes === 0) return "Even";
  return `${formatDuration(Math.abs(minutes))} net ${minutes > 0 ? "overtime" : "undertime"}`;
}

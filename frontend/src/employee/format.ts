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

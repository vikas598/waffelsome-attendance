import type { DayRecord } from "../api/types";
import { Badge } from "../components/ui";
import { formatDuration, formatTime } from "./format";

const COLOUR = {
  green: { label: "Target met", tone: "good" },
  orange: { label: "Short time", tone: "warn" },
  red: { label: "Critically short", tone: "bad" },
} as const;

/** The word carries the meaning; the colour only helps. */
function DayStatus({ day }: { day: DayRecord }) {
  if (day.colour) {
    const { label, tone } = COLOUR[day.colour];
    return <Badge tone={tone}>{label}</Badge>;
  }
  return day.status === "incomplete" ? (
    <Badge tone="warn">Incomplete: no checkout</Badge>
  ) : (
    <Badge tone="neutral">Checked in</Badge>
  );
}

export default function DaySummary({ day, timeZone }: { day: DayRecord; timeZone: string }) {
  return (
    <div className="space-y-1">
      <p>
        <DayStatus day={day} />
      </p>
      <p>
        In {formatTime(day.check_in_at, timeZone)}
        {day.check_out_at && `, out ${formatTime(day.check_out_at, timeZone)}`}
        {day.check_out_outlet_name && ` at ${day.check_out_outlet_name}`}
      </p>
      {day.status === "completed" && (
        <p>
          Worked {formatDuration(day.worked_minutes ?? 0)} of{" "}
          {formatDuration(day.required_minutes)}
          {!!day.short_minutes && `, ${formatDuration(day.short_minutes)} short`}
          {!!day.overtime_minutes && `, ${formatDuration(day.overtime_minutes)} overtime`}
        </p>
      )}
    </div>
  );
}

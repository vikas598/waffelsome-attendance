import type { DayRecord } from "../api/types";
import { formatDuration, formatTime } from "./format";

const COLOUR = {
  green: { label: "Target met", style: "text-good" },
  orange: { label: "Short time", style: "text-warn" },
  red: { label: "Critically short", style: "text-bad" },
};

/** The word carries the meaning; the colour only helps. */
function DayStatus({ day }: { day: DayRecord }) {
  if (day.colour) {
    const { label, style } = COLOUR[day.colour];
    return <span className={`font-semibold ${style}`}>{label}</span>;
  }
  return (
    <span className="font-semibold">
      {day.status === "incomplete" ? "Incomplete: no checkout" : "Checked in"}
    </span>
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

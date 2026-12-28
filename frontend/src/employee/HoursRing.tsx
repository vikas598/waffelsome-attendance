/** The hours of one day as a ring that fills towards the shift. */
import { useEffect, useState } from "react";

import type { DayRecord } from "../api/types";
import { Ring } from "../components/charts";
import { formatDuration, minutesBetween } from "./format";

export default function HoursRing({ day, serverNow }: { day: DayRecord; serverNow: string }) {
  const open = day.status === "open";
  const [passed, setPassed] = useState(0);

  // Counted from the server's time, then by how long the page has been up, never the phone's clock.
  useEffect(() => {
    setPassed(0);
    if (!open) return;
    const loaded = performance.now();
    const timer = window.setInterval(
      () => setPassed(Math.floor((performance.now() - loaded) / 60_000)),
      15_000,
    );
    return () => window.clearInterval(timer);
  }, [open, serverNow]);

  // A missed checkout has no hours to show.
  if (day.status === "incomplete") return null;

  const worked = open
    ? Math.max(0, minutesBetween(day.check_in_at, serverNow) + passed)
    : (day.worked_minutes ?? 0);
  const done = worked >= day.required_minutes;

  return (
    <div className="flex flex-col items-center gap-2 text-center">
      <Ring
        percent={Math.min(100, (worked / day.required_minutes) * 100)}
        size="size-40"
        stroke={done ? "stroke-good" : "stroke-brand"}
      >
        <span>
          <strong className="block text-xl tabular-nums">{formatDuration(worked)}</strong>
          <span className="text-xs text-muted">of {formatDuration(day.required_minutes)}</span>
        </span>
      </Ring>
      {open && (
        <p className="text-sm">
          {done ? "Shift hours done." : `${formatDuration(day.required_minutes - worked)} to go.`}
        </p>
      )}
    </div>
  );
}

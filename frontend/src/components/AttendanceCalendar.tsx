import { useState, type ReactNode } from "react";

import type { Calendar, DayRecord } from "../api/types";
import { formatDay, monthDates } from "../employee/format";
import { Badge, CARD, COLUMN, SPLIT } from "./ui";

/** What a date can be. The word in each box says it too, so the colour only helps. */
const KINDS = {
  full: {
    word: "Full",
    label: "Full shift or overtime",
    look: "border-good/40 bg-good/20 text-ink",
  },
  short: { word: "Short", label: "Short of the shift", look: "border-short/50 bg-short/25 text-ink" },
  low: {
    word: "Low",
    label: "Far short, usually under 75%",
    look: "border-brand/40 bg-brand/20 text-ink",
  },
  paid_leave: { word: "Leave", label: "Paid leave", look: "border-leave bg-leave/50 text-ink" },
  unpaid_leave: {
    word: "Unpaid",
    label: "Unpaid leave",
    look: "border-unpaid/40 bg-unpaid/20 text-ink",
  },
  absent: { word: "Absent", label: "No check-in, no leave", look: "border-ink/50 bg-ink/40 text-ink" },
  open: { word: "In", label: "Checked in", look: "border-ink bg-white text-ink" },
  incomplete: {
    word: "No out",
    label: "Missed checkout",
    look: "border-dashed border-short bg-white text-ink",
  },
};

const WORKED = { green: "full", orange: "short", red: "low" } as const;
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

/** A date with no check-in: leave, an absence, or nothing to show. */
function DayOff({ date, today, mark }: { date: string; today: string; mark?: keyof typeof KINDS }) {
  return (
    <div className={`${CARD} space-y-2`}>
      <h3 className="font-bold">{formatDay(date)}</h3>
      {mark ? (
        <p>
          <Badge tone={mark === "absent" ? "bad" : "neutral"}>
            {mark === "absent" ? KINDS.absent.word : KINDS[mark].label}
          </Badge>
        </p>
      ) : (
        <p>{date === today ? "No check-in yet today." : "Nothing recorded for this day."}</p>
      )}
      {mark === "absent" && <p>There is no check-in and no approved leave.</p>}
    </div>
  );
}

/** A month with every date coloured. Tapping one shows that day beside or under it. */
export default function AttendanceCalendar<T extends DayRecord>({
  month,
  calendar,
  days,
  showDay,
  startOn = "",
}: {
  month: string;
  calendar: Calendar;
  /** The days of this month with a check-in. */
  days: T[];
  showDay: (day: T) => ReactNode;
  /** The date to open first. Otherwise today, if it is in this month. */
  startOn?: string;
}) {
  const { today } = calendar;
  const [selected, setSelected] = useState(
    [startOn, today].find((date) => date.startsWith(month)) ?? "",
  );
  const worked = new Map(days.map((day) => [day.attendance_date, day]));
  const off = new Map(calendar.days.map((day) => [day.date, day.mark]));
  const dates = monthDates(month);
  const blanks = new Date(`${dates[0]}T00:00:00Z`).getUTCDay();

  const kindOf = (date: string): keyof typeof KINDS | undefined => {
    const day = worked.get(date);
    if (!day) return off.get(date);
    if (day.colour) return WORKED[day.colour];
    return day.status === "incomplete" ? "incomplete" : "open";
  };
  const chosen = worked.get(selected);

  return (
    <div className={SPLIT}>
      <div className={`${CARD} min-w-0 space-y-4 px-2! sm:px-4!`}>
        <div className="grid grid-cols-7 gap-1 text-center">
          {WEEKDAYS.map((name) => (
            <span key={name} aria-hidden="true" className="text-xs font-semibold text-muted">
              {name}
            </span>
          ))}
          {Array.from({ length: blanks }, (_, index) => (
            <span key={index} />
          ))}
          {dates.map((date) => {
            const kind = kindOf(date);
            return (
              <button
                key={date}
                type="button"
                aria-pressed={date === selected}
                aria-label={[formatDay(date), date === today && "today", kind && KINDS[kind].label]
                  .filter(Boolean)
                  .join(", ")}
                onClick={() => setSelected(date)}
                className={`press hover:brightness-95 flex min-h-12 min-w-0 cursor-pointer flex-col items-center justify-center rounded-md border-2 py-1 leading-tight ${
                  kind ? KINDS[kind].look : "border-line bg-white text-ink"
                } ${date === selected ? "ring-3 ring-heading ring-offset-1" : ""}`}
              >
                <span
                  className={`rounded-full px-1.5 text-sm font-semibold ${
                    date === today ? "ring-2 ring-current" : ""
                  }`}
                >
                  {Number(date.slice(8))}
                </span>
                <span className="text-[0.625rem]">{kind ? KINDS[kind].word : " "}</span>
              </button>
            );
          })}
        </div>
        <ul aria-label="Key" className="flex flex-wrap gap-x-4 gap-y-2 text-xs">
          {Object.values(KINDS).map((kind) => (
            <li key={kind.word} className="flex items-center gap-1.5">
              <span className={`rounded border-2 px-1.5 font-semibold ${kind.look}`}>
                {kind.word}
              </span>
              {kind.label}
            </li>
          ))}
        </ul>
      </div>
      <div className={COLUMN}>
        {selected &&
          (chosen ? (
            showDay(chosen)
          ) : (
            <DayOff date={selected} today={today} mark={off.get(selected)} />
          ))}
      </div>
    </div>
  );
}

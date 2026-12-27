import { useState } from "react";
import type { DayRecord, Today } from "../api/types";
import { useLoad } from "../components/hooks";
import { Button, Notice, PageTitle } from "../components/ui";
import DaySummary from "./DaySummary";
import EmployeeShell from "./EmployeeShell";
import { formatDay } from "./format";

/** "2026-01" moved by -1 is "2025-12". */
function shiftMonth(month: string, by: number): string {
  const [year, number] = month.split("-").map(Number);
  return new Date(Date.UTC(year, number - 1 + by, 1)).toISOString().slice(0, 7);
}

function monthName(month: string): string {
  return new Date(`${month}-01T00:00:00Z`).toLocaleDateString("en-IN", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
}

function Month({ current, timeZone }: { current: string; timeZone: string }) {
  const [month, setMonth] = useState(current);
  const { data: days, error } = useLoad<DayRecord[]>(`/me/attendance?month=${month}`);

  return (
    <>
      <div className="flex items-center justify-between gap-2">
        <Button variant="plain" onClick={() => setMonth(shiftMonth(month, -1))}>
          Earlier
        </Button>
        <h2 className="text-lg font-bold">{monthName(month)}</h2>
        <Button
          variant="plain"
          disabled={month >= current}
          onClick={() => setMonth(shiftMonth(month, 1))}
        >
          Later
        </Button>
      </div>
      <Notice error={error} />
      {!days && !error && <p>Loading…</p>}
      {days?.length === 0 && <p>No check-ins in this month.</p>}
      <ul className="divide-y divide-line">
        {days?.map((day) => (
          <li key={day.attendance_date} className="py-3">
            <h3 className="font-bold">
              {formatDay(day.attendance_date)}, {day.outlet_name}
            </h3>
            <DaySummary day={day} timeZone={timeZone} />
          </li>
        ))}
      </ul>
    </>
  );
}

export default function HistoryPage() {
  // The server says which month it is and which time zone to use.
  const { data: today, error } = useLoad<Today>("/me/today");

  return (
    <EmployeeShell>
      <PageTitle>My attendance</PageTitle>
      <Notice error={error} />
      {today && <Month current={today.attendance_date.slice(0, 7)} timeZone={today.timezone} />}
    </EmployeeShell>
  );
}

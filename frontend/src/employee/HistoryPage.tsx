import { useState } from "react";
import type { DayRecord, Today } from "../api/types";
import { useLoad } from "../components/hooks";
import MonthNav from "../components/MonthNav";
import { CARD, Notice, PageTitle } from "../components/ui";
import DaySummary from "./DaySummary";
import EmployeeShell from "./EmployeeShell";
import { formatDay } from "./format";
import MonthSummary from "./MonthSummary";

function Month({ current, timeZone }: { current: string; timeZone: string }) {
  const [month, setMonth] = useState(current);
  const { data: days, error } = useLoad<DayRecord[]>(`/me/attendance?month=${month}`);

  return (
    <>
      <MonthNav month={month} current={current} onChange={setMonth} />
      <MonthSummary month={month} current={current} />
      <Notice error={error} />
      {!days && !error && <p>Loading…</p>}
      {days?.length === 0 && <p>No check-ins in this month.</p>}
      <ul className="space-y-3">
        {days?.map((day) => (
          <li key={day.attendance_date} className={`${CARD} space-y-2`}>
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

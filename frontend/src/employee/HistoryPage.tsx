import { useState } from "react";
import type { Calendar, DayRecord, Today } from "../api/types";
import AttendanceCalendar from "../components/AttendanceCalendar";
import { useLoad } from "../components/hooks";
import MonthNav from "../components/MonthNav";
import { CARD, Notice, PageTitle } from "../components/ui";
import DaySummary from "./DaySummary";
import EmployeeShell from "./EmployeeShell";
import { formatDay } from "./format";
import MonthSummary from "./MonthSummary";
import Loader from "../components/Loader";

function Month({ current, timeZone }: { current: string; timeZone: string }) {
  const [month, setMonth] = useState(current);
  const days = useLoad<DayRecord[]>(`/me/attendance?month=${month}`);
  const calendar = useLoad<Calendar>(`/me/attendance/calendar?month=${month}`);
  const error = days.error || calendar.error;

  return (
    <>
      <MonthNav month={month} current={current} onChange={setMonth} />
      <Notice error={error} />
      {(!days.data || !calendar.data) && !error && <Loader />}
      {days.data && calendar.data && (
        <AttendanceCalendar
          key={month}
          month={month}
          calendar={calendar.data}
          days={days.data}
          aside={<MonthSummary month={month} current={current} />}
          showDay={(day) => (
            <div className={`${CARD} space-y-2`}>
              <h3 className="font-bold">
                {formatDay(day.attendance_date)}, {day.outlet_name}
              </h3>
              <DaySummary day={day} timeZone={timeZone} />
            </div>
          )}
        />
      )}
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
      {!today && !error && <Loader />}
      {today && <Month current={today.attendance_date.slice(0, 7)} timeZone={today.timezone} />}
    </EmployeeShell>
  );
}

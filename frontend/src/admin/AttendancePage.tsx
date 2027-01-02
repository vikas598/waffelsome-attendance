import { useState, type ReactNode } from "react";
import { Link, useSearchParams, type SetURLSearchParams } from "react-router-dom";

import { api } from "../api/client";
import type {
  AdminAttendance,
  AdminCorrection,
  AdminDay,
  Calendar,
  EmployeeDetail,
  EmployeeItem,
  Outlet,
} from "../api/types";
import AttendanceCalendar from "../components/AttendanceCalendar";
import DateFilter from "../components/DateFilter";
import { useAction, useLoad } from "../components/hooks";
import MonthNav from "../components/MonthNav";
import { Badge, Button, CARD, LIST, Notice, PageTitle, ROW, Select } from "../components/ui";
import DaySummary from "../employee/DaySummary";
import { formatDateTime, formatDay, monthDates } from "../employee/format";
import { REQUEST_STATUS } from "../employee/requestStatus";
import Loader from "../components/Loader";

const TYPE_LABEL = { missed_checkin: "Missed check-in", missed_checkout: "Missed checkout" };

/** The check-in photo, fetched only when asked for. The link stops working after five minutes. */
function Photo({ day }: { day: AdminDay }) {
  const [url, setUrl] = useState("");
  const [broken, setBroken] = useState(false);
  const action = useAction();

  if (!day.has_photo) {
    return (
      <p className="text-sm">
        {day.source === "correction"
          ? "No photo: added by a missed check-in request."
          : "Photo deleted."}
      </p>
    );
  }

  const show = () =>
    action.run(async () => {
      setBroken(false);
      setUrl((await api<{ url: string }>(`/admin/attendance/${day.id}/photo`)).url);
    });

  return (
    <div className="space-y-2">
      <Notice error={action.error || (broken ? "The photo could not be loaded." : "")} />
      {url && !broken && (
        <img
          src={url}
          alt={`Check-in photo of ${day.employee_name}, ${formatDay(day.attendance_date)}`}
          className="max-h-80 rounded-md border border-line"
          onError={() => setBroken(true)}
        />
      )}
      <Button
        variant="plain"
        disabled={action.busy}
        onClick={() => (url && !broken ? setUrl("") : void show())}
      >
        {url && !broken ? "Hide photo" : "Photo"}
      </Button>
    </div>
  );
}

function Row({ day, timeZone }: { day: AdminDay; timeZone: string }) {
  const distances = [
    day.check_in_distance_m !== null && `Check-in ${day.check_in_distance_m} m`,
    day.check_out_distance_m !== null && `checkout ${day.check_out_distance_m} m`,
  ].filter(Boolean);

  return (
    <li className={`${ROW} space-y-2`}>
      <h3 className="font-bold">
        <Link to={`/admin/employees/${day.employee_id}`} className="underline">
          {day.employee_name} ({day.employee_code})
        </Link>
        , {formatDay(day.attendance_date)}, {day.outlet_name}
      </h3>
      <DaySummary day={day} timeZone={timeZone} />
      {distances.length > 0 && (
        <p className="text-sm">{distances.join(", ")} from the outlet.</p>
      )}
      {day.corrections.map((correction) => (
        <p key={correction.approved_at + correction.type} className="rounded-md bg-tint px-3 py-2">
          {TYPE_LABEL[correction.type]} approved by {correction.approved_by},{" "}
          {formatDateTime(correction.approved_at, timeZone)}. Reason: {correction.reason}
        </p>
      ))}
      <Photo day={day} />
    </li>
  );
}

/** Everything one employee has asked to have filled in, whatever was decided. */
function Requests({ employeeId }: { employeeId: string }) {
  const { data, error } = useLoad<AdminCorrection[]>(
    `/admin/corrections?employee_id=${employeeId}`,
  );

  return (
    <section className="space-y-3">
      <h2 className="text-lg font-bold">Their missed entry requests</h2>
      <Notice error={error} />
      {!data && !error && <Loader />}
      {data?.length === 0 && <p>They have not sent any.</p>}
      <ul className={LIST}>
        {data?.map((request) => (
          <li key={request.id} className={`${ROW} space-y-2`}>
            <h3 className="font-bold">
              {TYPE_LABEL[request.type]}, {formatDay(request.attendance_date)}
            </h3>
            <p>
              <Badge tone={REQUEST_STATUS[request.status].tone}>
                {request.status === "pending" ? "Waiting" : REQUEST_STATUS[request.status].label}
              </Badge>
            </p>
            {request.check_in_at && (
              <p>Asked: arrived {formatDateTime(request.check_in_at, request.timezone)}</p>
            )}
            {request.check_out_at && (
              <p>Asked: left {formatDateTime(request.check_out_at, request.timezone)}</p>
            )}
            <p className="text-sm">Reason: {request.reason}</p>
            {request.admin_note && <p className="text-sm">Note: {request.admin_note}</p>}
          </li>
        ))}
      </ul>
    </section>
  );
}

type Change = (changes: Record<string, string>) => void;

/** One employee's month as a calendar, with the chosen day underneath. */
function EmployeeMonth({
  employeeId,
  month,
  day,
  current,
  onChange,
}: {
  employeeId: string;
  month: string;
  /** The date to open first, if any. */
  day: string;
  current: string;
  onChange: (month: string) => void;
}) {
  const dates = monthDates(month);
  const { data: list, error: listError } = useLoad<AdminAttendance>(
    `/admin/attendance?employee_id=${employeeId}&from=${dates[0]}&to=${dates[dates.length - 1]}`,
  );
  const { data: calendar, error: calendarError } = useLoad<Calendar>(
    `/admin/attendance/calendar?employee_id=${employeeId}&month=${month}`,
  );
  const error = listError || calendarError;

  return (
    <>
      <MonthNav month={month} current={current} onChange={onChange} />
      <Notice error={error} />
      {(!list || !calendar) && !error && <Loader />}
      {list && calendar && (
        <AttendanceCalendar
          key={month}
          month={month}
          calendar={calendar}
          startOn={day}
          days={list.rows}
          showDay={(day) => (
            <ul className={LIST}>
              <Row key={day.id} day={day} timeZone={list.timezone} />
            </ul>
          )}
        />
      )}
    </>
  );
}

function OneEmployee({
  employeeId,
  picker,
  chosen,
  day,
  onChange,
}: {
  employeeId: string;
  picker: ReactNode;
  /** The month in the address bar, if any. */
  chosen: string;
  /** The day in the address bar, if any. */
  day: string;
  onChange: Change;
}) {
  // The server says which day it is, whatever the computer's clock says.
  const person = useLoad<EmployeeDetail>(`/admin/employees/${employeeId}`);
  const current = person.data?.today.slice(0, 7);

  return (
    <>
      <div className={`${CARD} grid gap-3 sm:grid-cols-3`}>{picker}</div>
      <Notice error={person.error} />
      {current && (
        <EmployeeMonth
          employeeId={employeeId}
          month={/^\d{4}-(0[1-9]|1[0-2])$/.test(chosen) ? chosen : current}
          day={day}
          current={current}
          onChange={(month) => onChange({ month, day: "" })}
        />
      )}
      <Requests employeeId={employeeId} />
    </>
  );
}

/** Everyone's check-ins over a range of dates. */
function Everyone({
  search,
  setSearch,
  picker,
  change,
}: {
  search: URLSearchParams;
  setSearch: SetURLSearchParams;
  picker: ReactNode;
  change: Change;
}) {
  const { data, error } = useLoad<AdminAttendance>(`/admin/attendance?${search}`);
  const outlets = useLoad<Outlet[]>("/admin/outlets");

  const value = (name: string) => search.get(name) ?? "";
  const page = Number(value("page") || 1);
  const start = value("from") || data?.start || "";
  const end = value("to") || data?.end || "";

  const goTo = (number: number) => {
    const next = new URLSearchParams(search);
    next.set("page", String(number));
    setSearch(next);
  };

  return (
    <>
      <div className={`${CARD} grid gap-3 sm:grid-cols-3`}>
        <DateFilter
          label="From"
          value={start}
          onPick={(from) => from && change({ from, to: end < from ? from : end })}
        />
        <DateFilter
          label="To"
          min={start}
          value={end}
          onPick={(to) => to && change({ from: start, to })}
        />
        <Select
          label="Outlet"
          value={value("outlet_id")}
          onChange={(event) => change({ outlet_id: event.target.value })}
        >
          <option value="">All outlets</option>
          {outlets.data?.map((outlet) => (
            <option key={outlet.id} value={outlet.id}>
              {outlet.name}
            </option>
          ))}
        </Select>
        {picker}
        <Select
          label="Status"
          value={value("status")}
          onChange={(event) => change({ status: event.target.value })}
        >
          <option value="">Any status</option>
          <option value="open">Checked in</option>
          <option value="completed">Checked out</option>
          <option value="incomplete">Incomplete</option>
        </Select>
      </div>

      <Notice error={error || outlets.error} />
      {!data && !error && <Loader />}
      {data?.rows.length === 0 && (
        <p>No check-ins match. Choose an employee to see every date, with leave and absences.</p>
      )}
      <ul className={LIST}>
        {data?.rows.map((day) => <Row key={day.id} day={day} timeZone={data.timezone} />)}
      </ul>
      {data && (page > 1 || data.has_more) && (
        <div className="flex items-center justify-between gap-3">
          <Button variant="plain" disabled={page <= 1} onClick={() => goTo(page - 1)}>
            Previous page
          </Button>
          <span>Page {page}</span>
          <Button variant="plain" disabled={!data.has_more} onClick={() => goTo(page + 1)}>
            Next page
          </Button>
        </div>
      )}
    </>
  );
}

export default function AttendancePage() {
  const [search, setSearch] = useSearchParams();
  const employees = useLoad<EmployeeItem[]>("/admin/employees");
  const employeeId = search.get("employee_id") ?? "";

  /** Changes filters and goes back to the first page. */
  const change: Change = (changes) => {
    const next = new URLSearchParams(search);
    next.delete("page");
    for (const [name, chosen] of Object.entries(changes)) {
      if (chosen) next.set(name, chosen);
      else next.delete(name);
    }
    setSearch(next, { replace: true });
  };

  const picker = (
    <Select
      label="Employee"
      value={employeeId}
      onChange={(event) =>
        change({
          employee_id: event.target.value,
          day: "",
          ...(event.target.value ? {} : { month: "" }),
        })
      }
    >
      <option value="">Everyone</option>
      {employees.data
        ?.filter((employee) => employee.employee_code)
        .map((employee) => (
          <option key={employee.id} value={employee.id}>
            {employee.full_name} ({employee.employee_code})
          </option>
        ))}
    </Select>
  );

  return (
    <>
      <PageTitle>Attendance</PageTitle>
      <Notice error={employees.error} />
      {employeeId ? (
        <OneEmployee
          key={employeeId}
          employeeId={employeeId}
          picker={picker}
          chosen={search.get("month") ?? ""}
          day={search.get("day") ?? ""}
          onChange={change}
        />
      ) : (
        <Everyone search={search} setSearch={setSearch} picker={picker} change={change} />
      )}
    </>
  );
}

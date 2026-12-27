import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { api } from "../api/client";
import type {
  AdminAttendance,
  AdminCorrection,
  AdminDay,
  EmployeeItem,
  Outlet,
} from "../api/types";
import { useAction, useLoad } from "../components/hooks";
import { Button, Field, Notice, PageTitle, Select } from "../components/ui";
import DaySummary from "../employee/DaySummary";
import { formatDateTime, formatDay } from "../employee/format";
import { REQUEST_STATUS } from "../employee/requestStatus";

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
    <li className="space-y-1 py-4">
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
        <p key={correction.approved_at + correction.type} className="rounded-md bg-batter px-3 py-2">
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
    <section className="border-t border-line pt-4">
      <h2 className="text-lg font-bold">Their missed entry requests</h2>
      <Notice error={error} />
      {data?.length === 0 && <p>They have not sent any.</p>}
      <ul className="divide-y divide-line">
        {data?.map((request) => (
          <li key={request.id} className="space-y-1 py-3">
            <h3 className="font-bold">
              {TYPE_LABEL[request.type]}, {formatDay(request.attendance_date)}
            </h3>
            <p className={`font-semibold ${REQUEST_STATUS[request.status].style}`}>
              {request.status === "pending" ? "Waiting" : REQUEST_STATUS[request.status].label}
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

/**
 * A date box that filters once it holds a whole date. It keeps what is typed itself: the page
 * address updates a moment later, and a year being typed passes through 0002, 0020 and 0202.
 */
function DateFilter({
  label,
  value,
  min,
  onPick,
}: {
  label: string;
  value: string;
  min?: string;
  onPick: (date: string) => void;
}) {
  const [typed, setTyped] = useState(value);
  useEffect(() => setTyped(value), [value]);

  return (
    <Field
      label={label}
      type="date"
      min={min}
      value={typed}
      onChange={(event) => {
        setTyped(event.target.value);
        if (event.target.value >= "2000-01-01") onPick(event.target.value);
      }}
    />
  );
}

export default function AttendancePage() {
  const [search, setSearch] = useSearchParams();
  const { data, error } = useLoad<AdminAttendance>(`/admin/attendance?${search}`);
  const outlets = useLoad<Outlet[]>("/admin/outlets");
  const employees = useLoad<EmployeeItem[]>("/admin/employees");

  const value = (name: string) => search.get(name) ?? "";
  const page = Number(value("page") || 1);
  const start = value("from") || data?.start || "";
  const end = value("to") || data?.end || "";

  /** Changes filters and goes back to the first page. */
  const change = (changes: Record<string, string>) => {
    const next = new URLSearchParams(search);
    next.delete("page");
    for (const [name, chosen] of Object.entries(changes)) {
      if (chosen) next.set(name, chosen);
      else next.delete(name);
    }
    setSearch(next, { replace: true });
  };
  const goTo = (number: number) => {
    const next = new URLSearchParams(search);
    next.set("page", String(number));
    setSearch(next);
  };

  return (
    <>
      <PageTitle>Attendance</PageTitle>
      <div className="grid gap-3 sm:grid-cols-3">
        <DateFilter
          label="From"
          value={start}
          onPick={(from) => change({ from, to: end < from ? from : end })}
        />
        <DateFilter
          label="To"
          min={start}
          value={end}
          onPick={(to) => change({ from: start, to })}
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
        <Select
          label="Employee"
          value={value("employee_id")}
          onChange={(event) => change({ employee_id: event.target.value })}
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

      <Notice error={error || outlets.error || employees.error} />
      {!data && !error && <p>Loading…</p>}
      {data?.rows.length === 0 && (
        <p>No check-ins match. Days without a check-in are not listed here.</p>
      )}
      <ul className="divide-y divide-line">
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

      {value("employee_id") && (
        <Requests key={value("employee_id")} employeeId={value("employee_id")} />
      )}
    </>
  );
}

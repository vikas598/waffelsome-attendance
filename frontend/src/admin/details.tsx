/** What the dashboard's cards show: one person's month, and the names behind a number. */
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import type {
  AdminAttendance,
  AdminCorrection,
  AdminLeave,
  EmployeeItem,
  EmployeeMonth,
} from "../api/types";
import { useLoad } from "../components/hooks";
import { Waffle } from "../components/Loader";
import { Initials, Notice } from "../components/ui";
import { formatDay, formatDuration, formatRange, formatTime } from "../employee/format";

const LINK = "inline-flex min-h-11 items-center font-semibold underline";

function Fetching() {
  return (
    <p role="status">
      <Waffle className="mx-auto block size-10" />
      <span className="sr-only">Loading…</span>
    </p>
  );
}

export function Figure({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-muted">{label}</dt>
      <dd className="font-semibold tabular-nums">{children}</dd>
    </div>
  );
}

/** One employee's month. `person` is missing while the month's figures are on their way. */
export function PersonCard({ person }: { person: EmployeeMonth | undefined }) {
  if (!person) return <Fetching />;

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3">
        <Initials name={person.employee_name} />
        <p>
          <strong className="block text-base">{person.employee_name}</strong>
          <span className="text-muted">
            {person.employee_code}, {person.outlet_name}
          </span>
        </p>
      </div>
      <dl className="space-y-1">
        <Figure label="Days attended">{person.attendance_days}</Figure>
        <Figure label="Full shifts">{person.full_shift_days}</Figure>
        <Figure label="Paid leave">{person.paid_leave_days}</Figure>
        <Figure label="Unpaid leave">{person.unpaid_leave_days}</Figure>
        <Figure label="Absent">{person.absent_days}</Figure>
        <Figure label="Missed checkouts">{person.incomplete_days}</Figure>
        <Figure label="Short">{formatDuration(person.short_minutes)}</Figure>
        <Figure label="Overtime">{formatDuration(person.overtime_minutes)}</Figure>
      </dl>
      <Link to={`/admin/employees/${person.employee_id}`} className={LINK}>
        Open their page
      </Link>
    </div>
  );
}

function Names({ rows, to, link }: {
  rows: { id: number; name: string; note: string }[] | null;
  to: string;
  link: string;
}) {
  if (!rows) return <Fetching />;

  return (
    <div className="space-y-2">
      <ul className="divide-y divide-line">
        {rows.map((row) => (
          <li key={row.id} className="py-2">
            <strong className="block">{row.name}</strong>
            <span className="text-muted">{row.note}</span>
          </li>
        ))}
      </ul>
      <Link to={to} className={LINK}>
        {link}
      </Link>
    </div>
  );
}

export function CheckedIn() {
  const { data, error } = useLoad<AdminAttendance>("/admin/attendance");
  if (error) return <Notice error={error} />;
  const rows = data?.rows.map((row) => ({
    id: row.id,
    name: row.employee_name,
    note: `In ${formatTime(row.check_in_at, data.timezone)}, ${row.outlet_name}`,
  }));
  return <Names rows={rows ?? null} to="/admin/attendance" link="Open attendance" />;
}

export function WaitingForApproval() {
  const { data, error } = useLoad<EmployeeItem[]>("/admin/employees");
  if (error) return <Notice error={error} />;
  const rows = data
    ?.filter((item) => item.status === "pending")
    .map((item) => ({ id: item.id, name: item.full_name, note: item.phone }));
  return (
    <Names rows={rows ?? null} to="/admin/employees?status=pending" link="Approve or reject" />
  );
}

export function LeaveWaiting() {
  const { data, error } = useLoad<AdminLeave[]>("/admin/leaves?status=pending");
  if (error) return <Notice error={error} />;
  const rows = data?.map((leave) => ({
    id: leave.id,
    name: leave.employee_name,
    note: formatRange(leave.start_date, leave.end_date),
  }));
  return <Names rows={rows ?? null} to="/admin/requests" link="Open requests" />;
}

export function EntriesWaiting() {
  const { data, error } = useLoad<AdminCorrection[]>("/admin/corrections?status=pending");
  if (error) return <Notice error={error} />;
  const rows = data?.map((request) => ({
    id: request.id,
    name: request.employee_name,
    note: `${request.type === "missed_checkin" ? "Missed check-in" : "Missed checkout"}, ${formatDay(
      request.attendance_date,
    )}`,
  }));
  return <Names rows={rows ?? null} to="/admin/requests" link="Open requests" />;
}

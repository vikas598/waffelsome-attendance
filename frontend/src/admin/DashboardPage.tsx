import { Link } from "react-router-dom";

import type { Dashboard } from "../api/types";
import { usePolling } from "../components/hooks";
import MonthNav from "../components/MonthNav";
import { Notice, PageTitle } from "../components/ui";
import { useMonthly } from "../components/useMonthly";
import { formatDay, formatDuration, formatNet, monthName } from "../employee/format";
import OutletPrompt from "./OutletPrompt";

function Count({ label, value, to }: { label: string; value: number; to?: string }) {
  const content = (
    <>
      <span className="block text-2xl font-bold">{value}</span>
      <span className="text-sm">{label}</span>
    </>
  );
  return (
    <li>
      {to ? (
        <Link to={to} className="block rounded-md bg-batter p-3 underline">
          {content}
        </Link>
      ) : (
        <div className="rounded-md bg-batter p-3">{content}</div>
      )}
    </li>
  );
}

const CELL = "py-2 pr-4 text-left align-top";

export default function DashboardPage() {
  const { data, error, reload, month, current, setMonth } =
    useMonthly<Dashboard>("/admin/dashboard");
  usePolling(reload, 30_000);
  const today = data?.today;

  return (
    <>
      <PageTitle>Dashboard</PageTitle>
      <Notice error={error} />
      {current && <MonthNav month={month} current={current} onChange={setMonth} />}
      {!data && !error && <p>Loading…</p>}
      {data && today && (
        <>
          {today.active_outlets === 0 && (
            <OutletPrompt title="No active outlet yet." action="Add an outlet" />
          )}
          <section className="space-y-3">
            <h2 className="text-lg font-bold">Today, {formatDay(today.date)}</h2>
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Count label="Checked in" value={today.present} to="/admin/attendance" />
              <Count label="Not in yet" value={today.not_in} />
              <Count label="On leave" value={today.on_leave} />
              <Count label="Active employees" value={today.employees} to="/admin/employees?status=active" />
              <Count label="Active outlets" value={today.active_outlets} to="/admin/outlets" />
              <Count
                label="Waiting for approval"
                value={today.pending_approvals}
                to="/admin/employees?status=pending"
              />
              <Count label="Leave requests" value={today.pending_leaves} to="/admin/requests" />
              <Count
                label="Missed entry requests"
                value={today.pending_corrections}
                to="/admin/requests"
              />
            </ul>
          </section>

          <section className="space-y-3 border-t border-line pt-4">
            <h2 className="text-lg font-bold">{monthName(month)}</h2>
            <p>
              {formatDuration(data.company.short_minutes)} short,{" "}
              {formatDuration(data.company.overtime_minutes)} overtime,{" "}
              <strong>{formatNet(data.company.net_minutes)}</strong>. Missed checkouts:{" "}
              {data.company.incomplete_days}.
            </p>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-line">
                    <th className={CELL}>Outlet</th>
                    <th className={CELL}>Days attended</th>
                    <th className={CELL}>Short</th>
                    <th className={CELL}>Overtime</th>
                    <th className={CELL}>Balance</th>
                  </tr>
                </thead>
                <tbody>
                  {data.outlets.map((outlet) => (
                    <tr key={outlet.outlet_id} className="border-b border-line">
                      <td className={CELL}>{outlet.outlet_name}</td>
                      <td className={CELL}>{outlet.attendance_days}</td>
                      <td className={CELL}>{formatDuration(outlet.short_minutes)}</td>
                      <td className={CELL}>{formatDuration(outlet.overtime_minutes)}</td>
                      <td className={CELL}>{formatNet(outlet.net_minutes)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="space-y-2 border-t border-line pt-4">
            <h2 className="text-lg font-bold">Best performer</h2>
            {data.best.length === 0 ? (
              <p>
                No one qualifies yet. It takes a completed full shift, and being expected on at least
                half of the month's days so far.
              </p>
            ) : (
              <ul>
                {data.best.map((person) => (
                  <li key={person.employee_id}>
                    <strong>
                      {person.employee_name} ({person.employee_code})
                    </strong>
                    : {data.best_percent}%, a full shift on {person.full_shift_days} of{" "}
                    {person.expected_days} expected days
                  </li>
                ))}
              </ul>
            )}
            <h2 className="pt-2 text-lg font-bold">Most overtime</h2>
            {data.overtime_leaders.length === 0 ? (
              <p>No overtime this month.</p>
            ) : (
              <ol className="list-decimal pl-5">
                {data.overtime_leaders.map((person) => (
                  <li key={person.employee_id}>
                    {person.employee_name} ({person.employee_code}):{" "}
                    {formatDuration(person.overtime_minutes)}
                  </li>
                ))}
              </ol>
            )}
          </section>
        </>
      )}
    </>
  );
}

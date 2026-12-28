import { useState } from "react";
import { Link } from "react-router-dom";

import type { Outlet, Performance } from "../api/types";
import { useLoad } from "../components/hooks";
import MonthNav from "../components/MonthNav";
import { CARD, Notice, PageTitle, Select } from "../components/ui";
import { useMonthly } from "../components/useMonthly";
import { formatDuration, formatMoney, formatNet } from "../employee/format";
import Loader from "../components/Loader";
import CompareChart from "./CompareChart";

const CELL = "whitespace-nowrap py-2 pr-4 text-left align-top";

export default function PerformancePage() {
  const [outlet, setOutlet] = useState("");
  const [sort, setSort] = useState("name");
  const outlets = useLoad<Outlet[]>("/admin/outlets");
  const { data, error, month, current, setMonth } = useMonthly<Performance>(
    "/admin/performance",
    `sort=${sort}${outlet && `&outlet_id=${outlet}`}`,
  );

  return (
    <>
      <PageTitle>Performance</PageTitle>
      <div className={`${CARD} grid gap-3 sm:grid-cols-2`}>
        <Select label="Outlet" value={outlet} onChange={(e) => setOutlet(e.target.value)}>
          <option value="">All outlets</option>
          {outlets.data?.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </Select>
        <Select label="Order" value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="name">By name</option>
          <option value="overtime">Most overtime first</option>
        </Select>
      </div>
      {current && <MonthNav month={month} current={current} onChange={setMonth} />}
      <Notice error={error || outlets.error} />
      {!data && !error && <Loader />}
      {data?.rows.length === 0 && <p>No employees in this month.</p>}
      {data && data.rows.length > 0 && <CompareChart rows={data.rows} />}
      {data && data.rows.length > 0 && (
        <div className={`${CARD} overflow-x-auto`}>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line">
                {[
                  "Employee",
                  "Outlet",
                  "Attended",
                  "Paid leave",
                  "Unpaid leave",
                  "Absent",
                  "Missed checkouts",
                  "Short",
                  "Overtime",
                  "Balance",
                  data.finalized ? "Pay" : "Estimated pay",
                ].map((heading) => (
                  <th key={heading} className={`${CELL} whitespace-normal!`}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.rows.map((row) => (
                <tr key={row.employee_id} className="border-b border-line">
                  <td className={CELL}>
                    <Link to={`/admin/employees/${row.employee_id}`} className="underline">
                      {row.employee_name} ({row.employee_code})
                    </Link>
                  </td>
                  <td className={CELL}>{row.outlet_name}</td>
                  <td className={CELL}>{row.attendance_days}</td>
                  <td className={CELL}>{row.paid_leave_days}</td>
                  <td className={CELL}>{row.unpaid_leave_days}</td>
                  <td className={CELL}>{row.absent_days}</td>
                  <td className={CELL}>{row.incomplete_days}</td>
                  <td className={CELL}>{formatDuration(row.short_minutes)}</td>
                  <td className={CELL}>{formatDuration(row.overtime_minutes)}</td>
                  <td className={CELL}>{formatNet(row.net_minutes)}</td>
                  <td className={CELL}>{formatMoney(row.payable)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

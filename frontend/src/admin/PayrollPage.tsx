import { useState } from "react";
import { Link } from "react-router-dom";

import { api, download } from "../api/client";
import type { Payroll } from "../api/types";
import { useAction } from "../components/hooks";
import MonthNav from "../components/MonthNav";
import { Button, CARD, Field, Notice, PageTitle } from "../components/ui";
import { useMonthly } from "../components/useMonthly";
import { formatDay, formatDuration, formatMoney, monthName } from "../employee/format";
import Loader from "../components/Loader";
import PayChart from "./PayChart";

const CELL = "whitespace-nowrap py-2 pr-4 text-left align-top";

/** Finalize an ended month, or reopen a finalized one. */
function Lock({ data, show }: { data: Payroll; show: (next: Payroll) => void }) {
  const action = useAction();
  const [confirming, setConfirming] = useState(false);
  const [reason, setReason] = useState("");
  const month = data.month.slice(0, 7);
  const name = monthName(month);

  const post = (path: string, body: object) => async () => {
    show(await api<Payroll>(`/admin/payroll/${path}`, { method: "POST", body }));
    setConfirming(false);
    setReason("");
  };

  if (data.finalized) {
    return (
      <section className={`${CARD} space-y-3`}>
        <p>{name} is finalized. Its figures no longer change.</p>
        <form
          className="space-y-3"
          onSubmit={action.submit(post("reopen", { month, reason }))}
        >
          <Field
            label="Reason for reopening"
            required
            maxLength={500}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <Notice error={action.error} />
          <Button type="submit" variant="danger" disabled={action.busy}>
            Reopen {name}
          </Button>
        </form>
      </section>
    );
  }

  if (!data.ended) {
    return <p>{name} can be finalized once it has ended.</p>;
  }

  return (
    <section className={`${CARD} space-y-3`}>
      {data.waiting.length > 0 && (
        <div className="rounded-md border border-warn/50 bg-tint px-3 py-2">
          <p>
            Decide these on <Link to="/admin/requests" className="underline">Requests</Link> before
            finalizing:
          </p>
          <ul className="list-disc pl-5">
            {data.waiting.map((item, index) => (
              <li key={index}>
                {item.employee_name}: {item.kind}, {formatDay(item.date)}
              </li>
            ))}
          </ul>
        </div>
      )}
      <Notice error={action.error} />
      {confirming ? (
        <div className="space-y-3 rounded-md border border-line bg-tint p-3">
          <p>
            Finalize {name} for everyone? Its leave, requests and figures cannot change unless you
            reopen it.
          </p>
          <div className="flex gap-3">
            <Button
              disabled={action.busy}
              onClick={() => void action.run(post("finalize", { month }))}
            >
              Yes, finalize
            </Button>
            <Button variant="plain" onClick={() => setConfirming(false)}>
              Not yet
            </Button>
          </div>
        </div>
      ) : (
        <Button
          disabled={data.waiting.length > 0 || data.rows.length === 0}
          onClick={() => setConfirming(true)}
        >
          Finalize {name}
        </Button>
      )}
    </section>
  );
}

export default function PayrollPage() {
  const { data, error, setData, month, current, setMonth } =
    useMonthly<Payroll>("/admin/payroll");
  const file = useAction();

  return (
    <>
      <PageTitle
        action={
          <Button
            variant="plain"
            disabled={!month || file.busy}
            onClick={() =>
              void file.run(() =>
                download(`/admin/reports/monthly.csv?month=${month}`, `wafflesome-${month}.csv`),
              )
            }
          >
            Download CSV
          </Button>
        }
      >
        Payroll
      </PageTitle>
      {current && <MonthNav month={month} current={current} onChange={setMonth} />}
      <Notice error={error || file.error} />
      {!data && !error && <Loader />}
      {data && (
        <>
          <p className="rounded-md border border-line bg-tint p-4 text-lg">
            <strong>{data.finalized ? "Finalized" : "Estimate"}:</strong>{" "}
            {formatMoney(data.totals.payable)} to pay, after {formatMoney(data.totals.deduction)}{" "}
            deducted from {formatMoney(data.totals.salary_earned)}.
          </p>
          {data.rows.length > 0 && <PayChart rows={data.rows} />}
          {data.rows.length === 0 ? (
            <p>No one was employed in this month.</p>
          ) : (
            <div className={`${CARD} overflow-x-auto`}>
              <table className="w-full">
                <thead>
                  <tr className="border-b border-line">
                    {[
                      "Employee",
                      "Monthly salary",
                      "Salary for the month",
                      "Absent",
                      "Unpaid leave",
                      "Short time",
                      "Short time deduction",
                      "Total deduction",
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
                      <td className={CELL}>{formatMoney(row.monthly_salary)}</td>
                      <td className={CELL}>{formatMoney(row.salary_earned)}</td>
                      <td className={CELL}>{row.absent_days}</td>
                      <td className={CELL}>{row.unpaid_leave_days}</td>
                      <td className={CELL}>{formatDuration(row.short_minutes)}</td>
                      <td className={CELL}>{formatMoney(row.short_deduction)}</td>
                      <td className={CELL}>{formatMoney(row.deduction)}</td>
                      <td className={`${CELL} font-semibold`}>{formatMoney(row.payable)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Lock key={data.month} data={data} show={setData} />
        </>
      )}
    </>
  );
}

import type { ReactNode } from "react";

import type { MySummary } from "../api/types";
import { useLoad } from "../components/hooks";
import { CARD, Notice } from "../components/ui";
import { formatDuration, formatMoney, formatNet } from "./format";
import Loader from "../components/Loader";

function Line({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex justify-between gap-3">
      <dt>{label}</dt>
      <dd className="text-right font-semibold">{children}</dd>
    </div>
  );
}

/** The month's days, hours and salary estimate, for the employee themselves. */
export default function MonthSummary({ month, current }: { month: string; current: string }) {
  const { data, error } = useLoad<MySummary>(`/me/summary?month=${month}`);
  if (error) return <Notice error={error} />;
  if (!data) return <Loader />;
  if (!data.figures) return null;
  const figures = data.figures;
  const soFar = !data.finalized && month === current;

  return (
    <section className={`${CARD} space-y-3`}>
      <h3 className="font-bold">
        {data.finalized ? "Finalized" : soFar ? "Estimate so far" : "Estimate"}
      </h3>
      <dl className="space-y-1">
        <Line label="Days attended">{figures.attendance_days}</Line>
        <Line label="Paid leave">{figures.paid_leave_days}</Line>
        <Line label="Unpaid leave">{figures.unpaid_leave_days}</Line>
        <Line label="Absent">{figures.absent_days}</Line>
        {figures.incomplete_days > 0 && (
          <Line label="Missed checkouts">{figures.incomplete_days}</Line>
        )}
        <Line label="Worked">{formatDuration(figures.worked_minutes)}</Line>
        <Line label="Short time">{formatDuration(figures.short_minutes)}</Line>
        <Line label="Overtime">{formatDuration(figures.overtime_minutes)}</Line>
        <Line label="Balance">{formatNet(figures.net_minutes)}</Line>
      </dl>
      <dl className="space-y-1 border-t border-line pt-3">
        <Line label="Monthly salary">{formatMoney(figures.monthly_salary)}</Line>
        {figures.salary_earned !== figures.monthly_salary && (
          <Line label="Salary for this month">{formatMoney(figures.salary_earned)}</Line>
        )}
        <Line label="Deduction">{formatMoney(figures.deduction)}</Line>
        <Line label="Estimated pay">{formatMoney(figures.payable)}</Line>
      </dl>
      <p className="text-sm">
        Each absent or unpaid leave day is deducted at salary ÷ {figures.payroll_divisor}. Short
        time and overtime do not change pay.
      </p>
    </section>
  );
}

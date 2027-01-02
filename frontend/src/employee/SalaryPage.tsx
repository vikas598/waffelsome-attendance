import type { ReactNode } from "react";

import type { EmployeeMonth, MySummary } from "../api/types";
import Loader from "../components/Loader";
import MonthNav from "../components/MonthNav";
import { CARD, COLUMN, Notice, PageTitle, SPLIT } from "../components/ui";
import { useMonthly } from "../components/useMonthly";
import EmployeeShell from "./EmployeeShell";
import { formatDuration, formatMoney, monthName } from "./format";

const days = (count: number) => (count === 1 ? "1 day" : `${count} days`);

function Line({ label, note, strong = false, children }: {
  label: string;
  note?: string;
  strong?: boolean;
  children: ReactNode;
}) {
  return (
    <div className="flex items-baseline justify-between gap-4 py-2">
      <dt className={strong ? "font-bold" : ""}>
        {label}
        {note && <span className="block text-sm text-muted">{note}</span>}
      </dt>
      <dd className={`shrink-0 text-right tabular-nums ${strong ? "text-lg font-bold" : "font-semibold"}`}>
        {children}
      </dd>
    </div>
  );
}

/** The days lost, in one line: the server keeps one amount for both kinds. */
function daysLost(figures: EmployeeMonth): { label: string; note?: string } {
  const { absent_days: absent, unpaid_leave_days: unpaid } = figures;
  if (absent > 0 && unpaid > 0) {
    return {
      label: "Absent and unpaid leave",
      note: `${days(absent)} absent, ${days(unpaid)} unpaid leave`,
    };
  }
  if (unpaid > 0) return { label: "Unpaid leave", note: days(unpaid) };
  return { label: "Absent days", note: absent > 0 ? days(absent) : undefined };
}

function Pay({ figures, finalized, soFar }: {
  figures: EmployeeMonth;
  finalized: boolean;
  soFar: boolean;
}) {
  const lost = daysLost(figures);
  const minus = (amount: number) => (amount > 0 ? `- ${formatMoney(amount)}` : formatMoney(0));

  return (
    <div className={SPLIT}>
      <div className={COLUMN}>
        <section className={`${CARD} space-y-1 border-brand! text-center sm:p-6!`}>
          <h3 className="font-bold">{finalized ? "Final pay" : "Expected pay"}</h3>
          <p className="text-4xl font-bold text-brand tabular-nums">
            {formatMoney(figures.payable)}
          </p>
          <p className="text-sm text-muted">
            {finalized
              ? "This month is finalized."
              : soFar
                ? "For the full month, if you have no more absent, unpaid or short days."
                : "An estimate until the month is finalized."}
          </p>
        </section>

        <section className={CARD}>
          <h3 className="font-bold">How it is worked out</h3>
          <dl className="divide-y divide-line">
            <Line label="Monthly salary">{formatMoney(figures.monthly_salary)}</Line>
            {figures.salary_earned !== figures.monthly_salary && (
              <Line label="Salary for this month" note="You joined, left or had a salary change">
                {formatMoney(figures.salary_earned)}
              </Line>
            )}
            <Line label={lost.label} note={lost.note}>
              {minus(figures.deduction - figures.short_deduction)}
            </Line>
            <Line
              label="Short time"
              note={figures.short_minutes > 0 ? formatDuration(figures.short_minutes) : undefined}
            >
              {minus(figures.short_deduction)}
            </Line>
            <Line label="Total deduction" strong>
              {minus(figures.deduction)}
            </Line>
          </dl>
        </section>
      </div>

      <div className={COLUMN}>
        <section className={CARD}>
          <h3 className="font-bold">Your hours</h3>
          <dl className="divide-y divide-line">
            <Line label="Worked">{formatDuration(figures.worked_minutes)}</Line>
            <Line label="Short time">{formatDuration(figures.short_minutes)}</Line>
            <Line label="Overtime">{formatDuration(figures.overtime_minutes)}</Line>
            {figures.incomplete_days > 0 && (
              <Line label="Missed checkouts" note="Nothing is deducted for these">
                {figures.incomplete_days}
              </Line>
            )}
          </dl>
        </section>
        {/* A finalized month may have been worked out before short time was deducted. */}
        {!finalized && (
          <section className={`${CARD} space-y-2 text-sm`}>
            <h3 className="text-base font-bold">The rules</h3>
            <p>
              One day's pay is your monthly salary ÷ {figures.payroll_divisor}. An absent or unpaid
              leave day costs one day's pay.
            </p>
            <p>
              A short day costs the part of the shift you missed. Missing 2 hours of an 8 hour shift
              costs a quarter of a day's pay.
            </p>
            <p>Overtime does not add to your pay or make up for short time.</p>
          </section>
        )}
      </div>
    </div>
  );
}

/** What the employee can expect to be paid for a month, and why. */
export default function SalaryPage() {
  const { data, error, month, current, setMonth } = useMonthly<MySummary>("/me/summary");

  return (
    <EmployeeShell>
      <PageTitle>My salary</PageTitle>
      {current && <MonthNav month={month} current={current} onChange={setMonth} />}
      <Notice error={error} />
      {!data && !error && <Loader />}
      {data &&
        (data.figures ? (
          <Pay
            figures={data.figures}
            finalized={data.finalized}
            soFar={!data.finalized && month === current}
          />
        ) : (
          <p>You were not employed in {monthName(month)}.</p>
        ))}
    </EmployeeShell>
  );
}

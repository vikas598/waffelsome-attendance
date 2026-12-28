/** Each person's salary for the month, split into what is paid and what is deducted. */
import type { EmployeeMonth } from "../api/types";
import Peek from "../components/Peek";
import { CARD } from "../components/ui";
import { formatMoney } from "../employee/format";
import { PayCard } from "./details";

export default function PayChart({ rows }: { rows: EmployeeMonth[] }) {
  const max = Math.max(1, ...rows.map((row) => row.salary_earned));

  return (
    <section className={`${CARD} space-y-3`}>
      <h2 className="text-lg font-bold">Pay and deductions</h2>
      <p aria-hidden="true" className="flex gap-4 text-xs font-semibold">
        <span className="flex items-center gap-1.5">
          <span className="size-3 rounded-full bg-syrup" /> Pay
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-3 rounded-full bg-absent" /> Deducted
        </span>
      </p>
      <ul className="stagger max-h-96 overflow-y-auto">
        {rows.map((row) => (
          <li key={row.employee_id}>
            <Peek
              label={row.employee_name}
              card={<PayCard person={row} />}
              className="press block w-full space-y-1 rounded-lg px-2 py-2 hover:bg-cream"
            >
              <span className="flex flex-wrap justify-between gap-x-3 text-sm">
                <span className="font-semibold">{row.employee_name}</span>
                <span className="tabular-nums">
                  {formatMoney(row.payable)} pay, {formatMoney(row.deduction)} deducted
                </span>
              </span>
              <span
                className="bar-grow flex h-3 origin-left gap-0.5"
                style={{ width: `${(row.salary_earned / max) * 100}%` }}
              >
                {row.payable > 0 && (
                  <span className="rounded-full bg-syrup" style={{ flex: `${row.payable} 1 0` }} />
                )}
                {row.deduction > 0 && (
                  <span className="rounded-full bg-absent" style={{ flex: `${row.deduction} 1 0` }} />
                )}
              </span>
            </Peek>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** The month on the dashboard: the outlets, and the people who stand out. */
import type { Dashboard, EmployeeMonth, Performance } from "../api/types";
import { Bar, Ring } from "../components/charts";
import { useLoad, usePolling } from "../components/hooks";
import Peek from "../components/Peek";
import { CARD, Initials, Notice } from "../components/ui";
import { formatDuration, formatNet } from "../employee/format";
import { OutletCard, PersonCard } from "./details";

const PICK =
  "rounded-lg border border-transparent transition-[background-color,border-color,transform] duration-200 hover:border-line hover:bg-cream active:scale-[0.99]";

const days = (count: number) => (count === 1 ? "1 day" : `${count} days`);

/** Short time to the left of a middle line, overtime to the right, outlet by outlet. */
function Outlets({ data }: { data: Dashboard }) {
  const max = Math.max(
    60,
    ...data.outlets.flatMap((outlet) => [outlet.short_minutes, outlet.overtime_minutes]),
  );
  const { company } = data;

  return (
    <section className={`${CARD} space-y-3 rounded-xl! sm:p-6!`}>
      <div>
        <h2 className="text-2xl font-bold">By outlet</h2>
        <p className="text-muted">
          {formatDuration(company.short_minutes)} short,{" "}
          {formatDuration(company.overtime_minutes)} overtime,{" "}
          <strong className="text-ink">{formatNet(company.net_minutes)}</strong>. Missed checkouts:{" "}
          {company.incomplete_days}.
        </p>
      </div>
      <p aria-hidden="true" className="flex justify-between px-3 text-xs font-semibold">
        <span className="flex items-center gap-1.5">
          <span className="size-3 rounded-full bg-syrup" /> Short
        </span>
        <span className="flex items-center gap-1.5">
          Overtime <span className="size-3 rounded-full bg-good" />
        </span>
      </p>
      <ul className="space-y-1">
        {data.outlets.map((outlet) => (
          <li key={outlet.outlet_id}>
            <Peek
              label={outlet.outlet_name}
              className={`block w-full space-y-1.5 px-3 py-2 ${PICK}`}
              card={<OutletCard outlet={outlet} />}
            >
              <span className="flex flex-wrap items-baseline justify-between gap-x-3">
                <span className="font-semibold">{outlet.outlet_name}</span>
                <span className="text-xs text-muted">{days(outlet.attendance_days)} attended</span>
              </span>
              <span className="grid grid-cols-2 gap-0.5">
                <Bar value={outlet.short_minutes} max={max} fill="bg-syrup" from="right" />
                <Bar value={outlet.overtime_minutes} max={max} fill="bg-good" />
              </span>
              <span className="flex justify-between text-xs tabular-nums">
                <span>{formatDuration(outlet.short_minutes)}</span>
                <span>{formatDuration(outlet.overtime_minutes)}</span>
              </span>
            </Peek>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Best({ data, find }: {
  data: Dashboard;
  find: (id: number) => EmployeeMonth | undefined;
}) {
  const percent = data.best_percent ?? 0;
  const alone = data.best.length === 1;

  return (
    <section className="min-w-0 overflow-hidden rounded-xl border border-brand bg-white shadow-sm">
      <h2 className="bg-brand px-5 py-3 text-2xl font-bold text-white!">Best performer</h2>
      {data.best.length === 0 ? (
        <div className="flex flex-col items-center gap-3 p-5 text-center">
          <Ring percent={0}>
            <img src="/circle-log.png" alt="" className="w-14 opacity-40 grayscale" />
          </Ring>
          <p>
            No one qualifies yet. It takes a completed full shift, and being expected on at least
            half of the month's days so far.
          </p>
        </div>
      ) : (
        <ul className="p-3">
          {data.best.map((person) => (
            <li key={person.employee_id}>
              <Peek
                label={person.employee_name}
                card={<PersonCard person={find(person.employee_id)} />}
                className={`flex w-full items-center gap-4 p-3 ${alone ? "flex-col text-center!" : ""} ${PICK}`}
              >
                <Ring percent={percent}>
                  <span className="text-2xl font-bold tabular-nums">{percent}%</span>
                </Ring>
                <span>
                  <strong className="block font-title text-xl text-heading">
                    {person.employee_name}
                  </strong>
                  <span className="text-sm text-muted">{person.employee_code}</span>
                  <span className="block text-sm">
                    A full shift on {person.full_shift_days} of {person.expected_days} expected days
                  </span>
                </span>
              </Peek>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Overtime({ data, find }: {
  data: Dashboard;
  find: (id: number) => EmployeeMonth | undefined;
}) {
  const max = Math.max(1, ...data.overtime_leaders.map((person) => person.overtime_minutes));

  return (
    <section className={`${CARD} min-w-0 space-y-3 rounded-xl! sm:p-6!`}>
      <h2 className="text-2xl font-bold">Most overtime</h2>
      {data.overtime_leaders.length === 0 ? (
        <>
          <p className="text-muted">No overtime this month.</p>
          <div aria-hidden="true" className="space-y-3">
            {["w-4/5", "w-3/5", "w-2/5"].map((width) => (
              <div key={width} className={`h-3 rounded-full border border-dashed border-line ${width}`} />
            ))}
          </div>
        </>
      ) : (
        <ol className="space-y-1">
          {data.overtime_leaders.map((person, index) => (
            <li key={person.employee_id}>
              <Peek
                label={person.employee_name}
                card={<PersonCard person={find(person.employee_id)} />}
                className={`flex min-h-14 w-full items-center gap-3 px-3 py-2 ${PICK}`}
              >
                <Initials name={person.employee_name} />
                <span className="min-w-0 flex-1 space-y-1.5">
                  <span className="flex flex-wrap justify-between gap-x-3">
                    <span className="font-semibold">
                      {index + 1}. {person.employee_name} ({person.employee_code})
                    </span>
                    <span className="tabular-nums">{formatDuration(person.overtime_minutes)}</span>
                  </span>
                  <Bar value={person.overtime_minutes} max={max} fill="bg-good" />
                </span>
              </Peek>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

export default function MonthCharts({ data }: { data: Dashboard }) {
  const month = data.month.slice(0, 7);
  const figures = useLoad<Performance>(`/admin/performance?month=${month}`);
  usePolling(figures.reload, 30_000);
  const people = figures.data?.rows ?? [];
  const find = (id: number) => people.find((person) => person.employee_id === id);

  return (
    <div className="space-y-6">
      <Notice error={figures.error} />
      <div className="grid gap-6 lg:grid-cols-[22rem_minmax(0,1fr)]">
        <Best data={data} find={find} />
        <Overtime data={data} find={find} />
      </div>
      <Outlets data={data} />
    </div>
  );
}

/** The month on the dashboard: the staff days, the outlets, and the people who stand out. */
import { useState } from "react";

import type { Dashboard, EmployeeMonth, Performance } from "../api/types";
import { Bar, Ring, squares, WaffleChart, type Slice } from "../components/charts";
import { useLoad, usePolling } from "../components/hooks";
import Peek from "../components/Peek";
import { CARD, Initials, Notice } from "../components/ui";
import { useCountUp } from "../components/useCountUp";
import { formatDuration, formatNet } from "../employee/format";
import { Figure, PersonCard } from "./details";

const KINDS = [
  { key: "attended", label: "Attended", fill: "bg-syrup", field: "attendance_days" },
  { key: "paid", label: "Paid leave", fill: "bg-leave", field: "paid_leave_days" },
  { key: "unpaid", label: "Unpaid leave", fill: "bg-unpaid", field: "unpaid_leave_days" },
  { key: "absent", label: "Absent", fill: "bg-absent", field: "absent_days" },
] as const;

const PICK =
  "rounded-lg border border-transparent transition-[background-color,border-color,transform] duration-200 hover:border-line hover:bg-cream active:scale-[0.99]";

const days = (count: number) => (count === 1 ? "1 day" : `${count} days`);

function Total({ value }: { value: number }) {
  return <span className="text-2xl font-bold tabular-nums">{useCountUp(value)}</span>;
}

/** All the month's staff days as one waffle. Pointing at a kind lists who is in it. */
function StaffDays({ people }: { people: EmployeeMonth[] }) {
  const [hovered, setHovered] = useState("");
  const [picked, setPicked] = useState("");
  const active = hovered || picked;
  const slices: Slice[] = KINDS.map((kind) => ({
    key: kind.key,
    label: kind.label,
    fill: kind.fill,
    value: people.reduce((sum, person) => sum + person[kind.field], 0),
  }));
  const total = slices.reduce((sum, slice) => sum + slice.value, 0);
  const shares = squares(slices.map((slice) => slice.value));
  const kind = KINDS.find((item) => item.key === active);
  const inKind = kind
    ? people.filter((person) => person[kind.field] > 0).sort((a, b) => b[kind.field] - a[kind.field])
    : [];
  const pick = (key: string) => setPicked((now) => (now === key ? "" : key));

  return (
    <section className={`${CARD} space-y-4 rounded-xl! sm:p-6!`}>
      <div>
        <h2 className="text-2xl font-bold">Staff days</h2>
        <p className="text-muted">
          {total === 0
            ? "Nothing recorded this month yet. The waffle fills as days are worked."
            : "Each square is 1 in 100 of the staff days recorded this month."}
        </p>
      </div>
      <div className="grid items-start gap-6 md:grid-cols-[18rem_minmax(0,1fr)] xl:grid-cols-[18rem_16rem_minmax(0,1fr)]">
        <div className="flex justify-center">
          <WaffleChart slices={slices} active={active} onHover={setHovered} onPick={pick} />
        </div>
        <ul className="space-y-1" onPointerLeave={() => setHovered("")}>
          {slices.map((slice, index) => (
            <li key={slice.key}>
              <button
                type="button"
                aria-pressed={picked === slice.key}
                className={`flex min-h-14 w-full cursor-pointer items-center gap-3 px-3 text-left ${PICK} ${
                  active === slice.key ? "border-line! bg-cream" : ""
                }`}
                onPointerEnter={(event) => event.pointerType === "mouse" && setHovered(slice.key)}
                onClick={() => pick(slice.key)}
              >
                <span aria-hidden="true" className={`size-4 shrink-0 rounded ${slice.fill}`} />
                <span className="flex-1">
                  <span className="block font-semibold">{slice.label}</span>
                  <span className="text-xs text-muted">{shares[index]}%</span>
                </span>
                <Total value={slice.value} />
              </button>
            </li>
          ))}
        </ul>
        <div aria-live="polite" className="min-w-0 md:col-span-2 xl:col-span-1">
          {!kind ? (
            <p className="rounded-lg bg-cream p-4 text-sm text-muted">
              Point at a colour, or tap it, to see who it is.
            </p>
          ) : (
            <div className="rounded-lg bg-cream p-4">
              <h3 className="font-bold">{kind.label}</h3>
              {inKind.length === 0 ? (
                <p className="text-sm">No one this month.</p>
              ) : (
                <ul className="max-h-52 overflow-y-auto">
                  {inKind.map((person) => (
                    <li key={person.employee_id}>
                      <Peek
                        label={person.employee_name}
                        card={<PersonCard person={person} />}
                        className={`flex min-h-11 w-full items-center justify-between gap-3 px-2 text-sm ${PICK} hover:bg-white!`}
                      >
                        <span>{person.employee_name}</span>
                        <strong className="tabular-nums">{days(person[kind.field])}</strong>
                      </Peek>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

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
              card={
                <div className="space-y-2">
                  <strong className="block text-base">{outlet.outlet_name}</strong>
                  <dl className="space-y-1">
                    <Figure label="Days attended">{outlet.attendance_days}</Figure>
                    <Figure label="Missed checkouts">{outlet.incomplete_days}</Figure>
                    <Figure label="Short">{formatDuration(outlet.short_minutes)}</Figure>
                    <Figure label="Overtime">{formatDuration(outlet.overtime_minutes)}</Figure>
                    <Figure label="Balance">{formatNet(outlet.net_minutes)}</Figure>
                  </dl>
                </div>
              }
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
      {figures.data && <StaffDays people={people} />}
      <div className="grid gap-6 lg:grid-cols-[22rem_minmax(0,1fr)]">
        <Best data={data} find={find} />
        <Overtime data={data} find={find} />
      </div>
      <Outlets data={data} />
    </div>
  );
}

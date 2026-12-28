/** The month's people side by side, on one measure at a time. */
import { useState } from "react";

import type { EmployeeMonth } from "../api/types";
import { Bar } from "../components/charts";
import Peek from "../components/Peek";
import { CARD, FilterChip } from "../components/ui";
import { formatDuration } from "../employee/format";
import { PersonCard } from "./details";

const days = (count: number) => (count === 1 ? "1 day" : `${count} days`);

const MEASURES = [
  { key: "attendance_days", label: "Days attended", fill: "bg-syrup", text: days },
  { key: "absent_days", label: "Absent", fill: "bg-absent", text: days },
  { key: "short_minutes", label: "Short time", fill: "bg-syrup", text: formatDuration },
  { key: "overtime_minutes", label: "Overtime", fill: "bg-good", text: formatDuration },
] as const;

export default function CompareChart({ rows }: { rows: EmployeeMonth[] }) {
  const [chosen, setChosen] = useState<(typeof MEASURES)[number]["key"]>("attendance_days");
  const measure = MEASURES.find((item) => item.key === chosen) ?? MEASURES[0];
  const sorted = [...rows].sort((a, b) => b[chosen] - a[chosen]);
  const max = Math.max(1, ...rows.map((row) => row[chosen]));

  return (
    <section className={`${CARD} space-y-3`}>
      <h2 className="text-lg font-bold">Compare</h2>
      <div className="flex flex-wrap gap-2" role="group" aria-label="What to compare">
        {MEASURES.map((item) => (
          <FilterChip key={item.key} pressed={item.key === chosen} onClick={() => setChosen(item.key)}>
            {item.label}
          </FilterChip>
        ))}
      </div>
      <ol className="stagger max-h-96 overflow-y-auto">
        {sorted.map((person) => (
          <li key={person.employee_id}>
            <Peek
              label={person.employee_name}
              card={<PersonCard person={person} />}
              className="press block w-full space-y-1 rounded-lg px-2 py-2 hover:bg-cream"
            >
              <span className="flex flex-wrap justify-between gap-x-3 text-sm">
                <span className="font-semibold">{person.employee_name}</span>
                <span className="tabular-nums">{measure.text(person[chosen])}</span>
              </span>
              <Bar value={person[chosen]} max={max} fill={measure.fill} />
            </Peek>
          </li>
        ))}
      </ol>
    </section>
  );
}

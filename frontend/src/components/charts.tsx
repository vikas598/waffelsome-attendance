/** Charts drawn by hand. Every value is also written out, so colour never says it alone. */

import { useState, type ReactNode } from "react";

import type { EmployeeMonth } from "../api/types";

const SQUARES = 100;

export type Slice = { key: string; label: string; value: number; fill: string };

/** What a day of a month can be, in the order the waffle fills. */
export const DAY_KINDS = [
  { key: "attended", label: "Attended", fill: "bg-syrup", field: "attendance_days" },
  { key: "paid", label: "Paid leave", fill: "bg-leave", field: "paid_leave_days" },
  { key: "unpaid", label: "Unpaid leave", fill: "bg-unpaid", field: "unpaid_leave_days" },
  { key: "absent", label: "Absent", fill: "bg-absent", field: "absent_days" },
] as const;

export const monthSlices = (people: EmployeeMonth[]): Slice[] =>
  DAY_KINDS.map((kind) => ({
    key: kind.key,
    label: kind.label,
    fill: kind.fill,
    value: people.reduce((sum, person) => sum + person[kind.field], 0),
  }));

/** One person's month: the waffle over its figures. Pointing at a figure brings its squares up. */
export function MonthWaffle({ figures }: { figures: EmployeeMonth }) {
  const [hovered, setHovered] = useState("");
  const [picked, setPicked] = useState("");
  const active = hovered || picked;
  const slices = monthSlices([figures]);
  const pick = (key: string) => setPicked((now) => (now === key ? "" : key));

  return (
    <div className="flex flex-col items-center gap-3">
      <WaffleChart slices={slices} active={active} onHover={setHovered} onPick={pick} />
      <ul className="w-full" onPointerLeave={() => setHovered("")}>
        {slices.map((slice) => (
          <li key={slice.key}>
            <button
              type="button"
              aria-pressed={picked === slice.key}
              className={`press flex min-h-11 w-full cursor-pointer items-center gap-3 rounded-lg px-2 text-left hover:bg-cream ${
                active === slice.key ? "bg-cream" : ""
              }`}
              onPointerEnter={(event) => event.pointerType === "mouse" && setHovered(slice.key)}
              onClick={() => pick(slice.key)}
            >
              <span aria-hidden="true" className={`size-4 shrink-0 rounded ${slice.fill}`} />
              <span className="flex-1">{slice.label}</span>
              <strong className="tabular-nums">{slice.value}</strong>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** How many of the 100 squares each value gets. Anything above zero gets at least one. */
export function squares(values: number[]): number[] {
  const total = values.reduce((sum, value) => sum + value, 0);
  if (total === 0) return values.map(() => 0);
  const exact = values.map((value) => (value / total) * SQUARES);
  const counts = exact.map((share) => (share > 0 ? Math.max(1, Math.floor(share)) : 0));
  let left = SQUARES - counts.reduce((sum, count) => sum + count, 0);
  const byRemainder = exact
    .map((share, index) => ({ index, rest: share - Math.floor(share), value: values[index] }))
    .filter((item) => item.value > 0)
    .sort((a, b) => b.rest - a.rest);
  for (let i = 0; left > 0; i++, left--) counts[byRemainder[i % byRemainder.length].index]++;
  // Rounding small values up to one square can overshoot: the largest gives those back.
  for (; left < 0; left++) counts[counts.indexOf(Math.max(...counts))]--;
  return counts;
}

/** A square waffle whose 100 pockets are shared out between the slices. */
export function WaffleChart({
  slices,
  active,
  onHover,
  onPick,
}: {
  slices: Slice[];
  /** The slice to bring forward, or "" for all of them. */
  active: string;
  onHover: (key: string) => void;
  onPick: (key: string) => void;
}) {
  const counts = squares(slices.map((slice) => slice.value));
  const pockets = slices.flatMap((slice, i) => Array<Slice>(counts[i]).fill(slice));

  return (
    // The list beside it says all of this in words, and works from the keyboard.
    <div
      aria-hidden="true"
      className="grid aspect-square w-full max-w-72 grid-cols-10 gap-1 rounded-2xl border-4 border-[#d9a45b] bg-[#f3d9a4] p-2"
      onPointerLeave={() => onHover("")}
    >
      {Array.from({ length: SQUARES }, (_, index) => {
        const slice = pockets[index];
        return (
          <span
            key={index}
            className={`cell-pour rounded-[3px] shadow-[inset_0_2px_2px_rgb(0_0_0/0.18)] transition-opacity duration-200 ${
              slice ? `${slice.fill} cursor-pointer` : "bg-[#fbeed3]"
            } ${active && slice?.key !== active ? "opacity-25" : ""}`}
            style={{ animationDelay: `${index * 6}ms` }}
            onPointerEnter={(event) => event.pointerType === "mouse" && onHover(slice?.key ?? "")}
            onClick={() => slice && onPick(slice.key)}
          />
        );
      })}
    </div>
  );
}

/** A ring filled to a percentage, around whatever is put inside it. */
export function Ring({
  percent,
  size = "size-28",
  stroke = "stroke-brand",
  children,
}: {
  percent: number;
  size?: string;
  stroke?: string;
  children: ReactNode;
}) {
  return (
    <span className={`relative inline-flex shrink-0 items-center justify-center ${size}`}>
      <svg viewBox="0 0 100 100" aria-hidden="true" className="absolute inset-0 -rotate-90">
        <circle cx="50" cy="50" r="44" fill="none" strokeWidth="8" className="stroke-tint" />
        {percent > 0 && (
          <circle
            cx="50"
            cy="50"
            r="44"
            fill="none"
            strokeWidth="8"
            strokeLinecap="round"
            pathLength="100"
            strokeDasharray={`${percent} 100`}
            className={`ring-draw transition-[stroke-dasharray] duration-500 ${stroke}`}
          />
        )}
      </svg>
      {children}
    </span>
  );
}

/** A bar as long as its share of the largest, growing out from one end. */
export function Bar({ value, max, fill, from = "left" }: {
  value: number;
  max: number;
  fill: string;
  from?: "left" | "right";
}) {
  return (
    <span
      className={`flex h-3 overflow-hidden rounded-full bg-cream ${from === "right" ? "justify-end" : ""}`}
    >
      {value > 0 && (
        <span
          className={`bar-grow h-full rounded-full transition-[width] duration-500 ${fill} ${from === "right" ? "origin-right" : "origin-left"}`}
          // The least that can still be seen.
          style={{ width: `${Math.max(3, (value / max) * 100)}%` }}
        />
      )}
    </span>
  );
}

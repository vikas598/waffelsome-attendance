/** Charts drawn by hand. Every value is also written out, so colour never says it alone. */

import type { ReactNode } from "react";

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

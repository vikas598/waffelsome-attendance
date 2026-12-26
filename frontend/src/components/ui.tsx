import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from "react";

import type { Status } from "../api/types";

const CONTROL = "mt-1 block min-h-11 w-full rounded-md border border-syrup/40 bg-white px-3 py-2";

export function Field({ label, hint, ...input }: InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  hint?: string;
}) {
  return (
    <label className="block font-medium">
      {label}
      <input className={CONTROL} {...input} />
      {hint && <span className="mt-1 block text-sm font-normal opacity-80">{hint}</span>}
    </label>
  );
}

export function Select({ label, children, ...select }: SelectHTMLAttributes<HTMLSelectElement> & {
  label: string;
}) {
  return (
    <label className="block font-medium">
      {label}
      <select className={CONTROL} {...select}>
        {children}
      </select>
    </label>
  );
}

const VARIANTS = {
  primary: "bg-syrup text-white",
  plain: "border border-syrup/40 bg-white",
  danger: "border border-bad bg-white text-bad",
};

export function Button({ variant = "primary", ...button }: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: keyof typeof VARIANTS;
}) {
  return (
    <button
      type="button"
      {...button}
      className={`min-h-11 rounded-md px-4 py-2 font-semibold disabled:opacity-50 ${VARIANTS[variant]} ${button.className ?? ""}`}
    />
  );
}

export function Notice({ error, done }: { error?: string; done?: string }) {
  if (error) {
    return (
      <p role="alert" className="rounded-md border-l-4 border-bad bg-red-50 px-3 py-2 text-bad">
        {error}
      </p>
    );
  }
  if (done) {
    return (
      <p role="status" className="rounded-md border-l-4 border-good bg-green-50 px-3 py-2 text-good">
        {done}
      </p>
    );
  }
  return null;
}

const STATUS_STYLE: Record<Status, string> = {
  pending: "text-warn",
  active: "text-good",
  rejected: "text-bad",
  suspended: "text-bad",
  deactivated: "text-syrup/70",
};

export const STATUS_LABEL: Record<Status, string> = {
  pending: "Pending",
  active: "Active",
  rejected: "Rejected",
  suspended: "Suspended",
  deactivated: "Deactivated",
};

/** The word carries the meaning; the colour only helps. */
export function StatusText({ status }: { status: Status }) {
  return <span className={`font-semibold ${STATUS_STYLE[status]}`}>{STATUS_LABEL[status]}</span>;
}

export function PageTitle({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-2xl font-bold">{children}</h1>
      {action}
    </div>
  );
}

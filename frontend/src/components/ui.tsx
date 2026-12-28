import {
  useId,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";

import type { Status } from "../api/types";
import Icon from "./icons";

const LABEL = "text-xs font-bold uppercase tracking-widest text-brand";
const CONTROL =
  "mt-1 block min-h-11 w-full rounded-sm border border-field bg-cream px-3 py-2 text-base font-normal text-ink";

export const CARD = "card rounded-md border border-line bg-white p-4 shadow-sm";
/** One panel holding divided rows, in place of a card for each. */
export const LIST =
  "stagger divide-y divide-line rounded-md border border-line bg-white shadow-sm empty:hidden";
export const ROW = "row p-4";
/** Two columns on a computer, with the narrow one last or first. One column on a phone. */
export const SPLIT = "grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]";
export const SIDE_FIRST = "grid items-start gap-6 lg:grid-cols-[22rem_minmax(0,1fr)]";
/** A column inside either of them. */
export const COLUMN = "min-w-0 space-y-6";

const BADGE = "inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold";
const TONE = {
  good: "border-good/30 bg-green-50 text-good",
  warn: "border-warn/30 bg-orange-50 text-warn",
  bad: "border-bad/30 bg-red-50 text-bad",
  neutral: "border-line bg-cream text-muted",
};
export type Tone = keyof typeof TONE;

export function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <span className={`${BADGE} ${TONE[tone]}`}>{children}</span>;
}

export function Field({ label, hint, ...input }: InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  hint?: string;
}) {
  const note = hint && <span className="mt-1 block text-sm text-muted">{hint}</span>;
  if (input.type === "password") {
    return <PasswordField label={label} note={note} {...input} />;
  }
  return (
    <label className="block">
      <span className={LABEL}>{label}</span>
      <input className={CONTROL} {...input} />
      {note}
    </label>
  );
}

/** A box for a few lines of writing. */
export function TextArea({ label, ...input }: TextareaHTMLAttributes<HTMLTextAreaElement> & {
  label: string;
}) {
  return (
    <label className="block">
      <span className={LABEL}>{label}</span>
      <textarea className={CONTROL} rows={3} {...input} />
    </label>
  );
}

/** A password box with a button to show what was typed. */
function PasswordField({ label, note, ...input }: InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  note: ReactNode;
}) {
  const [shown, setShown] = useState(false);
  const id = useId();

  // Not wrapped in one label: the button's name would become part of the box's name.
  return (
    <div>
      <label htmlFor={id} className={LABEL}>
        {label}
      </label>
      <div className="relative">
        <input
          {...input}
          id={id}
          type={shown ? "text" : "password"}
          autoCapitalize="none"
          spellCheck={false}
          className={`${CONTROL} pr-12`}
        />
        <button
          type="button"
          aria-controls={id}
          aria-label={`${shown ? "Hide" : "Show"} ${label.toLowerCase()}`}
          onClick={() => setShown(!shown)}
          className="absolute top-1 right-0 bottom-0 flex w-11 cursor-pointer items-center justify-center text-muted hover:text-ink"
        >
          <Icon name={shown ? "eyeOff" : "eye"} />
        </button>
      </div>
      {note}
    </div>
  );
}

export function Select({ label, children, ...select }: SelectHTMLAttributes<HTMLSelectElement> & {
  label: string;
}) {
  return (
    <label className="block">
      <span className={LABEL}>{label}</span>
      <select className={CONTROL} {...select}>
        {children}
      </select>
    </label>
  );
}

const BUTTON =
  "press inline-flex min-h-11 items-center justify-center rounded border px-4 py-2 text-center text-sm font-bold uppercase tracking-wide disabled:opacity-50";
const VARIANTS = {
  primary: "border-brand bg-brand text-white enabled:hover:bg-brand-dark",
  plain: "border-ink bg-white text-ink enabled:hover:bg-tint",
  danger: "border-bad bg-white text-bad enabled:hover:bg-red-50",
};

export const buttonClass = (variant: keyof typeof VARIANTS = "primary") =>
  `${BUTTON} ${VARIANTS[variant]}`;

export function Button({ variant = "primary", ...button }: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: keyof typeof VARIANTS;
}) {
  return (
    <button
      type="button"
      {...button}
      className={`${buttonClass(variant)} ${button.className ?? ""}`}
    />
  );
}

export function Notice({ error, done }: { error?: string; done?: string }) {
  if (error) {
    return (
      <p role="alert" className="rounded-md border border-bad/40 bg-red-50 px-3 py-2 text-bad">
        {error}
      </p>
    );
  }
  if (done) {
    return (
      <p role="status" className="rounded-md border border-good/40 bg-green-50 px-3 py-2 text-good">
        {done}
      </p>
    );
  }
  return null;
}

const STATUS_TONE: Record<Status, Tone> = {
  pending: "warn",
  active: "good",
  rejected: "bad",
  suspended: "bad",
  deactivated: "neutral",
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
  return <Badge tone={STATUS_TONE[status]}>{STATUS_LABEL[status]}</Badge>;
}

export function PageTitle({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
      <h1 className="font-display text-4xl font-bold uppercase tracking-wide text-heading after:block after:h-0.5 after:w-12 after:bg-brand">
        {children}
      </h1>
      {action}
    </div>
  );
}

/** A person's photo in a circle, or their initials. Their name is always beside it. */
export function Avatar({ name, src, size = "size-11 text-sm" }: {
  name: string;
  src?: string | null;
  size?: string;
}) {
  // The link that failed to load, so that a new one is tried again.
  const [failed, setFailed] = useState<string | null>(null);
  if (!src || failed === src) return <Initials name={name} size={size} />;
  return (
    <img
      src={src}
      alt=""
      loading="lazy"
      onError={() => setFailed(src)}
      className={`${size} shrink-0 rounded-full bg-tint object-cover`}
    />
  );
}

/** The first letters of a name, in a circle. The name itself is always beside it. */
export function Initials({ name, size = "size-11 text-sm" }: { name: string; size?: string }) {
  const letters = name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0])
    .join("");
  return (
    <span
      aria-hidden="true"
      className={`${size} flex shrink-0 items-center justify-center rounded-full bg-tint font-bold uppercase text-brand`}
    >
      {letters}
    </span>
  );
}

export function FilterChip({ pressed, ...button }: ButtonHTMLAttributes<HTMLButtonElement> & {
  pressed: boolean;
}) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      {...button}
      className={`press min-h-11 rounded-full border px-4 text-sm font-semibold ${
        pressed ? "border-brand bg-brand text-white" : "border-line bg-white enabled:hover:bg-tint"
      }`}
    />
  );
}

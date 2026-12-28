import { useEffect, useState } from "react";

import { api } from "../api/client";
import type { Leave, LeaveOverview, LeavePreview, MySummary, Today } from "../api/types";
import { MonthWaffle } from "../components/charts";
import { useAction, useLoad } from "../components/hooks";
import {
  Badge,
  Button,
  CARD,
  COLUMN,
  LIST,
  Notice,
  PageTitle,
  ROW,
  SIDE_FIRST,
  TextArea,
} from "../components/ui";
import EmployeeShell from "./EmployeeShell";
import { addDays, formatDay, formatRange, monthDates, monthName, shiftMonth } from "./format";
import { REQUEST_STATUS } from "./requestStatus";
import Loader from "../components/Loader";

const days = (count: number) => (count === 1 ? "1 day" : `${count} days`);

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
/** The server refuses a longer request. */
const MAX_DAYS = 31;

/** A month to pick leave from: tap the first day, then the last. */
function DatePicker({
  today,
  earliest,
  start,
  end,
  onChange,
}: {
  today: string;
  earliest: string;
  start: string;
  end: string;
  onChange: (start: string, end: string) => void;
}) {
  const [month, setMonth] = useState(today.slice(0, 7));
  const dates = monthDates(month);
  const blanks = new Date(`${dates[0]}T00:00:00Z`).getUTCDay();

  const pick = (date: string) => {
    const oneDay = start !== "" && start === end;
    if (oneDay && date === start) onChange("", "");
    else if (oneDay && date > start && date <= addDays(start, MAX_DAYS - 1)) onChange(start, date);
    else onChange(date, date);
  };

  return (
    <fieldset className="space-y-2">
      <legend className="text-xs font-bold uppercase tracking-widest text-brand">Days</legend>
      <p className="text-sm text-muted">
        Tap the first day, then the last. For one day, tap it once.
      </p>
      <div className="flex items-center justify-between gap-2">
        <Button
          variant="plain"
          aria-label="Earlier month"
          disabled={month <= earliest.slice(0, 7)}
          onClick={() => setMonth(shiftMonth(month, -1))}
        >
          ‹
        </Button>
        <span aria-live="polite" className="font-semibold">
          {monthName(month)}
        </span>
        <Button
          variant="plain"
          aria-label="Later month"
          onClick={() => setMonth(shiftMonth(month, 1))}
        >
          ›
        </Button>
      </div>
      <div className="grid grid-cols-7 gap-1 text-center">
        {WEEKDAYS.map((name) => (
          <span key={name} aria-hidden="true" className="text-xs font-semibold text-muted">
            {name}
          </span>
        ))}
        {Array.from({ length: blanks }, (_, index) => (
          <span key={index} />
        ))}
        {dates.map((date) => {
          const chosen = start !== "" && date >= start && date <= end;
          const edge = date === start || date === end;
          return (
            <button
              key={date}
              type="button"
              disabled={date < earliest}
              aria-pressed={chosen}
              aria-label={date === today ? `${formatDay(date)}, today` : formatDay(date)}
              onClick={() => pick(date)}
              className={`press enabled:hover:brightness-95 min-h-11 min-w-0 cursor-pointer rounded-md border-2 text-sm font-semibold disabled:cursor-default disabled:border-transparent disabled:text-muted/50 ${
                chosen
                  ? edge
                    ? "border-brand bg-brand/20"
                    : "border-brand/20 bg-brand/10"
                  : "border-line bg-white"
              } ${date === today ? "underline underline-offset-4" : ""}`}
            >
              {Number(date.slice(8))}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

/** What the chosen dates would cost, asked of the server as they change. */
function Preview({ start, end }: { start: string; end: string }) {
  const [preview, setPreview] = useState<LeavePreview | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true; // ignores an answer for dates that have since changed
    setPreview(null);
    setError("");
    api<LeavePreview>(`/me/leaves/preview?start=${start}&end=${end}`)
      .then((result) => current && setPreview(result))
      .catch((failure: Error) => current && setError(failure.message));
    return () => {
      current = false;
    };
  }, [start, end]);

  if (error) return <Notice error={error} />;
  if (!preview) return <Loader />;
  return (
    <p className="rounded-md bg-tint px-3 py-2">
      {days(preview.days)}: {preview.paid} paid, {preview.unpaid} unpaid.
      {preview.unpaid > 0 &&
        ` ${days(preview.unpaid)} of salary ${preview.unpaid === 1 ? "is" : "are"} deducted.`}
    </p>
  );
}

function AskForLeave({ today, onSent }: { today: string; onSent: () => Promise<void> }) {
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [reason, setReason] = useState("");
  const action = useAction();
  const earliest = addDays(today, -7);

  const send = async () => {
    await api("/me/leaves", {
      method: "POST",
      body: { start_date: start, end_date: end, reason: reason || null },
    });
    setStart("");
    setEnd("");
    setReason("");
    await onSent();
  };

  return (
    <form className={`${CARD} space-y-3`} onSubmit={action.submit(send, "Sent to your admin.")}>
      <h2 className="text-lg font-bold">Ask for leave</h2>
      <DatePicker
        today={today}
        earliest={earliest}
        start={start}
        end={end}
        onChange={(first, last) => {
          setStart(first);
          setEnd(last);
        }}
      />
      <p aria-live="polite">
        {start ? <strong>{formatRange(start, end)}</strong> : "No days chosen yet."}
      </p>
      {start && <Preview start={start} end={end} />}
      <TextArea
        label="Reason (optional)"
        maxLength={500}
        placeholder="Why do you want this leave?"
        value={reason}
        onChange={(event) => setReason(event.target.value)}
      />
      <Notice error={action.error} done={action.done} />
      <Button type="submit" disabled={action.busy || !start}>
        Ask for leave
      </Button>
    </form>
  );
}

function Request({ leave, onChange }: { leave: Leave; onChange: () => Promise<void> }) {
  const [asking, setAsking] = useState(false);
  const action = useAction();
  const unpaid = leave.days.filter((day) => !day.is_paid);

  const cancel = () =>
    action.run(async () => {
      await api(`/me/leaves/${leave.id}/cancel`, { method: "POST" });
      await onChange();
    });

  return (
    <li className={`${ROW} space-y-2`}>
      <h3 className="font-bold">{formatRange(leave.start_date, leave.end_date)}</h3>
      <p>
        <Badge tone={REQUEST_STATUS[leave.status].tone}>{REQUEST_STATUS[leave.status].label}</Badge>
      </p>
      {leave.status === "approved" && (
        <p>
          {days(leave.days.length - unpaid.length)} paid
          {unpaid.length > 0 &&
            `, unpaid: ${unpaid.map((day) => formatDay(day.date)).join(", ")}`}
        </p>
      )}
      {leave.reason && <p className="text-sm">Your reason: {leave.reason}</p>}
      {leave.admin_note && <p className="text-sm">Admin's note: {leave.admin_note}</p>}
      <Notice error={action.error} />
      {leave.can_cancel &&
        (asking ? (
          <div className="flex gap-3">
            <Button variant="danger" disabled={action.busy} onClick={() => void cancel()}>
              Cancel this leave
            </Button>
            <Button variant="plain" onClick={() => setAsking(false)}>
              Keep it
            </Button>
          </div>
        ) : (
          <Button variant="plain" onClick={() => setAsking(true)}>
            Cancel
          </Button>
        ))}
    </li>
  );
}

/** This month's paid leave as waffle squares, one for each day allowed. */
function PaidDays({ left, allowance }: { left: number; allowance: number }) {
  return (
    <section className={`${CARD} space-y-3`}>
      <p className="text-lg">
        <strong>
          {left} of {allowance}
        </strong>{" "}
        paid days left this month.
      </p>
      <div aria-hidden="true" className="flex flex-wrap gap-2">
        {Array.from({ length: allowance }, (_, index) => (
          <span
            key={index}
            className={`cell-pour size-12 rounded-lg border-4 border-[#d9a45b] shadow-[inset_0_2px_3px_rgb(0_0_0/0.18)] ${
              index < left ? "bg-syrup" : "bg-[#fbeed3]"
            }`}
            style={{ animationDelay: `${index * 90}ms` }}
          />
        ))}
      </div>
    </section>
  );
}

function ThisMonth({ month }: { month: string }) {
  const { data, error } = useLoad<MySummary>(`/me/summary?month=${month}`);
  if (error) return <Notice error={error} />;
  if (!data) return <Loader />;
  if (!data.figures) return null;

  return (
    <section className={`${CARD} space-y-3`}>
      <h2 className="text-lg font-bold">{monthName(month)} so far</h2>
      <MonthWaffle figures={data.figures} />
    </section>
  );
}

export default function LeavePage() {
  const today = useLoad<Today>("/me/today");
  const { data, error, reload } = useLoad<LeaveOverview>("/me/leaves");

  return (
    <EmployeeShell>
      <PageTitle>Leave</PageTitle>
      <Notice error={error || today.error} />
      <div className={SIDE_FIRST}>
        <div className={COLUMN}>
          {data && <PaidDays left={data.balance.paid_left} allowance={data.balance.allowance} />}
          {!today.data && !today.error && <Loader />}
          {today.data && <AskForLeave today={today.data.attendance_date} onSent={reload} />}
        </div>
        <section className="min-w-0 space-y-3">
          <h2 className="text-lg font-bold">Your requests</h2>
          {!data && !error && <Loader />}
          {data?.requests.length === 0 && <p>You have not asked for leave yet.</p>}
          <ul className={LIST}>
            {data?.requests.map((leave) => (
              <Request key={leave.id} leave={leave} onChange={reload} />
            ))}
          </ul>
          {data && (
            // Fetched again when a request changes, so a cancelled leave leaves the waffle.
            <ThisMonth
              key={data.requests.map((item) => item.status).join()}
              month={data.balance.month.slice(0, 7)}
            />
          )}
        </section>
      </div>
    </EmployeeShell>
  );
}

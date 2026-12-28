import { useEffect, useState } from "react";

import { api } from "../api/client";
import type { Leave, LeaveOverview, LeavePreview, Today } from "../api/types";
import { useAction, useLoad } from "../components/hooks";
import {
  Badge,
  Button,
  CARD,
  COLUMN,
  Field,
  LIST,
  Notice,
  PageTitle,
  ROW,
  SIDE_FIRST,
} from "../components/ui";
import EmployeeShell from "./EmployeeShell";
import { addDays, formatDay, formatRange } from "./format";
import { REQUEST_STATUS } from "./requestStatus";

const days = (count: number) => (count === 1 ? "1 day" : `${count} days`);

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
  if (!preview) return <p>Checking those dates…</p>;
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
      <div className="grid gap-3 min-[26rem]:grid-cols-2 lg:grid-cols-1">
        <Field
          label="From"
          type="date"
          required
          min={earliest}
          value={start}
          onChange={(event) => {
            setStart(event.target.value);
            // One day is the common case.
            if (!end || end < event.target.value) setEnd(event.target.value);
          }}
        />
        <Field
          label="To"
          type="date"
          required
          min={start || earliest}
          value={end}
          onChange={(event) => setEnd(event.target.value)}
        />
      </div>
      {start && end && <Preview start={start} end={end} />}
      <Field
        label="Reason (optional)"
        maxLength={500}
        value={reason}
        onChange={(event) => setReason(event.target.value)}
      />
      <Notice error={action.error} done={action.done} />
      <Button type="submit" disabled={action.busy}>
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

export default function LeavePage() {
  const today = useLoad<Today>("/me/today");
  const { data, error, reload } = useLoad<LeaveOverview>("/me/leaves");

  return (
    <EmployeeShell>
      <PageTitle>Leave</PageTitle>
      <Notice error={error || today.error} />
      <div className={SIDE_FIRST}>
        <div className={COLUMN}>
          {data && (
            <p className="rounded-md border border-line bg-tint p-4 text-lg">
              <strong>
                {data.balance.paid_left} of {data.balance.allowance}
              </strong>{" "}
              paid days left this month.
            </p>
          )}
          {today.data && <AskForLeave today={today.data.attendance_date} onSent={reload} />}
        </div>
        <section className="min-w-0 space-y-3">
          <h2 className="text-lg font-bold">Your requests</h2>
          {!data && !error && <p>Loading…</p>}
          {data?.requests.length === 0 && <p>You have not asked for leave yet.</p>}
          <ul className={LIST}>
            {data?.requests.map((leave) => (
              <Request key={leave.id} leave={leave} onChange={reload} />
            ))}
          </ul>
        </section>
      </div>
    </EmployeeShell>
  );
}

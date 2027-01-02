import { useState } from "react";

import { api } from "../api/client";
import type { Correction, Today } from "../api/types";
import Dropdown from "../components/Dropdown";
import { useAction, useLoad } from "../components/hooks";
import {
  Badge,
  Button,
  CARD,
  Field,
  LIST,
  Notice,
  PageTitle,
  ROW,
  SIDE_FIRST,
} from "../components/ui";
import { useSpotlight } from "../components/useSpotlight";
import EmployeeShell from "./EmployeeShell";
import { addDays, formatDateTime, formatDay } from "./format";
import { REQUEST_STATUS } from "./requestStatus";
import Loader from "../components/Loader";

const TYPE_LABEL = { missed_checkin: "Missed check-in", missed_checkout: "Missed checkout" };

const MISSED: { value: Correction["type"]; label: string }[] = [
  { value: "missed_checkout", label: "I forgot to check out" },
  { value: "missed_checkin", label: "I could not check in" },
];

function Form({ today, onSent }: { today: string; onSent: () => Promise<void> }) {
  const [type, setType] = useState<Correction["type"]>("missed_checkout");
  const [day, setDay] = useState(today);
  const [arrived, setArrived] = useState("");
  const [left, setLeft] = useState("");
  const [reason, setReason] = useState("");
  const action = useAction();
  const checkIn = type === "missed_checkin";

  const send = async () => {
    await api("/me/corrections", {
      method: "POST",
      body: {
        type,
        attendance_date: day,
        check_in_time: checkIn ? arrived : null,
        check_out_time: left || null,
        reason,
      },
    });
    setArrived("");
    setLeft("");
    setReason("");
    await onSent();
  };

  return (
    <form className={`${CARD} space-y-3`} onSubmit={action.submit(send, "Sent to your admin.")}>
      <Dropdown
        label="What was missed?"
        value={type}
        options={MISSED}
        onChange={setType}
      />
      <Field
        label="Day"
        type="date"
        required
        min={addDays(today, -7)}
        max={today}
        value={day}
        hint="A shift that ran past midnight belongs to the day it started."
        onChange={(event) => setDay(event.target.value)}
      />
      {checkIn && (
        <Field
          label="Time you arrived"
          type="time"
          required
          value={arrived}
          onChange={(event) => setArrived(event.target.value)}
        />
      )}
      <Field
        label="Time you left"
        type="time"
        required={!checkIn || day < today}
        value={left}
        hint={checkIn && day === today ? "Leave empty if you are still at work." : undefined}
        onChange={(event) => setLeft(event.target.value)}
      />
      <Field
        label="What happened?"
        required
        maxLength={500}
        value={reason}
        onChange={(event) => setReason(event.target.value)}
      />
      <Notice error={action.error} done={action.done} />
      <Button type="submit" disabled={action.busy}>
        Send to admin
      </Button>
    </form>
  );
}

export default function FixPage() {
  const today = useLoad<Today>("/me/today");
  const { data: requests, error, reload } = useLoad<Correction[]>("/me/corrections");
  const zone = today.data?.timezone;
  useSpotlight(Boolean(requests && today.data));

  return (
    <EmployeeShell>
      <PageTitle>Fix attendance</PageTitle>
      <Notice error={error || today.error} />
      <div className={SIDE_FIRST}>
        <div className="min-w-0">
          {today.data && <Form today={today.data.attendance_date} onSent={reload} />}
        </div>
        <section className="min-w-0 space-y-3">
          <h2 className="text-lg font-bold">Your requests</h2>
          {!requests && !error && <Loader />}
          {requests?.length === 0 && <p>Nothing sent yet.</p>}
          <ul className={LIST}>
            {zone &&
              requests?.map((request) => (
                <li
                  key={request.id}
                  id={`correction-${request.id}`}
                  className={`${ROW} space-y-2`}
                >
                  <h3 className="font-bold">
                    {TYPE_LABEL[request.type]}, {formatDay(request.attendance_date)}
                  </h3>
                  <p>
                    <Badge tone={REQUEST_STATUS[request.status].tone}>
                      {REQUEST_STATUS[request.status].label}
                    </Badge>
                  </p>
                  {request.check_in_at && <p>Arrived {formatDateTime(request.check_in_at, zone)}</p>}
                  {request.check_out_at && <p>Left {formatDateTime(request.check_out_at, zone)}</p>}
                  <p className="text-sm">Your reason: {request.reason}</p>
                  {request.admin_note && (
                    <p className="text-sm">Admin's note: {request.admin_note}</p>
                  )}
                </li>
              ))}
          </ul>
        </section>
      </div>
    </EmployeeShell>
  );
}

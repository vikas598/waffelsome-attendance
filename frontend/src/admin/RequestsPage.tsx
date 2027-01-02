import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { api } from "../api/client";
import type { AdminCorrection, AdminLeave, RequestStatus } from "../api/types";
import { useAction, useLoad } from "../components/hooks";
import { Button, Field, FilterChip, LIST, Notice, PageTitle, ROW } from "../components/ui";
import { useSpotlight } from "../components/useSpotlight";
import { formatDateTime, formatDay, formatRange } from "../employee/format";
import Loader from "../components/Loader";

const FILTERS: { status: RequestStatus; label: string }[] = [
  { status: "pending", label: "Waiting" },
  { status: "approved", label: "Approved" },
  { status: "rejected", label: "Rejected" },
  { status: "cancelled", label: "Cancelled" },
];

function Who({ request }: { request: AdminLeave | AdminCorrection }) {
  return (
    <Link to={`/admin/employees/${request.employee_id}`} className="underline">
      {request.employee_name} ({request.employee_code})
    </Link>
  );
}

function LeaveCard({ leave, onDone }: { leave: AdminLeave; onDone: () => Promise<void> }) {
  const [note, setNote] = useState("");
  const [override, setOverride] = useState("");
  const action = useAction();
  const pending = leave.status === "pending";
  const full = leave.days.some((day) => day.full);

  const decide = (outcome: "approve" | "reject") =>
    action.run(async () => {
      try {
        await api(`/admin/leaves/${leave.id}/${outcome}`, {
          method: "POST",
          body: {
            note: note || null,
            ...(outcome === "approve" && { override_reason: override || null }),
          },
        });
      } catch (failure) {
        // The counts may have changed since this was loaded.
        await onDone();
        throw failure;
      }
      await onDone();
    });

  return (
    <li id={`leave-${leave.id}`} className={`${ROW} space-y-2`}>
      <h3 className="font-bold">
        <Who request={leave} />, {formatRange(leave.start_date, leave.end_date)}
      </h3>
      {leave.reason && <p>Reason: {leave.reason}</p>}
      <p>
        {leave.paid} paid, {leave.unpaid} unpaid
      </p>
      <ul className="text-sm">
        {leave.days.map((day) => (
          <li key={day.date}>
            {formatDay(day.date)}
            {day.outlet_name && `, ${day.outlet_name}`}:{" "}
            {day.worked ? (
              "worked that day, so it is left out"
            ) : (
              <span className={day.full ? "font-bold text-bad" : ""}>
                {day.others_on_leave} of {leave.limit} others on leave
                {day.full && ", full"}
              </span>
            )}
          </li>
        ))}
      </ul>
      {leave.override_reason && <p>Approved over the limit: {leave.override_reason}</p>}
      {leave.admin_note && <p>Note: {leave.admin_note}</p>}
      {pending && (
        <>
          <Field
            label="Note to the employee (optional)"
            maxLength={500}
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
          {full && (
            <Field
              label="Reason for going over the limit"
              maxLength={500}
              value={override}
              hint="Needed to approve. It is kept in the audit log."
              onChange={(event) => setOverride(event.target.value)}
            />
          )}
          <Notice error={action.error} />
          <div className="flex gap-3">
            <Button
              disabled={action.busy || (full && !override.trim())}
              onClick={() => void decide("approve")}
            >
              {full ? "Approve anyway" : "Approve"}
            </Button>
            <Button variant="danger" disabled={action.busy} onClick={() => void decide("reject")}>
              Reject
            </Button>
          </div>
        </>
      )}
    </li>
  );
}

function CorrectionCard({ request, onDone }: {
  request: AdminCorrection;
  onDone: () => Promise<void>;
}) {
  const [note, setNote] = useState("");
  const action = useAction();
  const zone = request.timezone;
  const time = (moment: string | null) => (moment ? formatDateTime(moment, zone) : "none");

  const decide = (outcome: "approve" | "reject") =>
    action.run(async () => {
      await api(`/admin/corrections/${request.id}/${outcome}`, {
        method: "POST",
        body: { note: note || null },
      });
      await onDone();
    });

  return (
    <li id={`correction-${request.id}`} className={`${ROW} space-y-2`}>
      <h3 className="font-bold">
        <Who request={request} />,{" "}
        {request.type === "missed_checkin" ? "missed check-in" : "missed checkout"},{" "}
        {formatDay(request.attendance_date)}
      </h3>
      <p>Reason: {request.reason}</p>
      <table className="text-sm">
        <thead>
          <tr className="text-left">
            <th />
            <th className="px-3 font-semibold">Recorded</th>
            <th className="px-3 font-semibold">Asked for</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th className="text-left font-semibold">In</th>
            <td className="px-3">{time(request.recorded_check_in_at)}</td>
            <td className="px-3">{request.check_in_at ? time(request.check_in_at) : "no change"}</td>
          </tr>
          <tr>
            <th className="text-left font-semibold">Out</th>
            <td className="px-3">{time(request.recorded_check_out_at)}</td>
            <td className="px-3">{time(request.check_out_at)}</td>
          </tr>
        </tbody>
      </table>
      {request.admin_note && <p>Note: {request.admin_note}</p>}
      {request.status === "pending" && (
        <>
          <Field
            label="Note to the employee (optional)"
            maxLength={500}
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
          <Notice error={action.error} />
          <div className="flex gap-3">
            <Button disabled={action.busy} onClick={() => void decide("approve")}>
              Approve
            </Button>
            <Button variant="danger" disabled={action.busy} onClick={() => void decide("reject")}>
              Reject
            </Button>
          </div>
        </>
      )}
    </li>
  );
}

function Lists({ status }: { status: RequestStatus }) {
  const leaves = useLoad<AdminLeave[]>(`/admin/leaves?status=${status}`);
  const corrections = useLoad<AdminCorrection[]>(`/admin/corrections?status=${status}`);
  const missing = useSpotlight(Boolean(leaves.data && corrections.data));

  return (
    <>
      {missing && (
        <p className="rounded-md border border-line bg-tint px-3 py-2">
          That request is no longer in this list. Look under the other buttons above.
        </p>
      )}
      <section className="space-y-3">
        <h2 className="text-lg font-bold">Leave</h2>
        <Notice error={leaves.error} />
        {!leaves.data && !leaves.error && <Loader />}
        {leaves.data?.length === 0 && <p>No leave requests here.</p>}
        <ul className={LIST}>
          {leaves.data?.map((leave) => (
            <LeaveCard key={leave.id} leave={leave} onDone={leaves.reload} />
          ))}
        </ul>
      </section>
      <section className="space-y-3">
        <h2 className="text-lg font-bold">Missed check-ins and checkouts</h2>
        <Notice error={corrections.error} />
        {!corrections.data && !corrections.error && <Loader />}
        {corrections.data?.length === 0 && <p>No missed entries here.</p>}
        <ul className={LIST}>
          {corrections.data?.map((request) => (
            <CorrectionCard key={request.id} request={request} onDone={corrections.reload} />
          ))}
        </ul>
      </section>
    </>
  );
}

export default function RequestsPage() {
  const [search, setSearch] = useSearchParams();
  const status = (search.get("status") as RequestStatus | null) ?? "pending";

  return (
    <>
      <PageTitle>Requests</PageTitle>
      <div className="flex flex-wrap gap-2" role="group" aria-label="Filter by decision">
        {FILTERS.map((filter) => (
          <FilterChip
            key={filter.status}
            pressed={filter.status === status}
            onClick={() => setSearch({ status: filter.status })}
          >
            {filter.label}
          </FilterChip>
        ))}
      </div>
      <Lists key={status} status={status} />
    </>
  );
}

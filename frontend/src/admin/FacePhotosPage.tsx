import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { api } from "../api/client";
import type { AdminFacePhoto } from "../api/types";
import { useAction, useLoad } from "../components/hooks";
import Loader from "../components/Loader";
import { Button, Field, FilterChip, LIST, Notice, PageTitle, ROW } from "../components/ui";
import { formatDateTime } from "../employee/format";
import FaceResults from "./FaceResults";

type Show = "pending" | "approved" | "missing";

const FILTERS: { show: Show; label: string; empty: string }[] = [
  { show: "pending", label: "Waiting", empty: "No face photos are waiting." },
  { show: "approved", label: "Approved", empty: "No face photos are approved yet." },
  { show: "missing", label: "Not sent", empty: "Every active employee has sent one." },
];

function FaceCard({ face, show, onDone }: {
  face: AdminFacePhoto;
  show: Show;
  onDone: () => Promise<void>;
}) {
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState("");
  const action = useAction();

  const decide = (outcome: "approve" | "reject") =>
    action.run(async () => {
      await api(`/admin/face-photos/${face.id}/${outcome}`, {
        method: "POST",
        body: outcome === "reject" ? { reason } : undefined,
      });
      await onDone();
    });

  return (
    <li className={`${ROW} space-y-3`}>
      <h2 className="font-bold">
        <Link to={`/admin/employees/${face.employee_id}`} className="underline">
          {face.employee_name} ({face.employee_code})
        </Link>
      </h2>
      {face.photo_url && (
        <img
          src={face.photo_url}
          alt={`Face photo of ${face.employee_name}`}
          className="max-h-96 w-full max-w-sm rounded-md bg-tint object-contain"
        />
      )}
      {face.id !== null && (
        <>
          <p className="text-sm">
            {show === "approved" && face.decided_at
              ? `Approved ${formatDateTime(face.decided_at, "Asia/Kolkata")}`
              : face.sent_at && `Sent ${formatDateTime(face.sent_at, "Asia/Kolkata")}`}
          </p>
          <Notice error={action.error} />
          {asking ? (
            <form
              className="space-y-3"
              onSubmit={(event) => {
                event.preventDefault();
                void decide("reject");
              }}
            >
              <Field
                label="What should they do differently?"
                required
                maxLength={500}
                value={reason}
                hint="They see this. The photo is deleted now."
                onChange={(event) => setReason(event.target.value)}
              />
              <div className="flex gap-3">
                <Button type="submit" variant="danger" disabled={action.busy || !reason.trim()}>
                  Delete and ask again
                </Button>
                <Button variant="plain" disabled={action.busy} onClick={() => setAsking(false)}>
                  Cancel
                </Button>
              </div>
            </form>
          ) : (
            <div className="flex flex-wrap gap-3">
              {show === "pending" && (
                <Button disabled={action.busy} onClick={() => void decide("approve")}>
                  Approve
                </Button>
              )}
              <Button variant="plain" disabled={action.busy} onClick={() => setAsking(true)}>
                Ask for a new photo
              </Button>
            </div>
          )}
        </>
      )}
    </li>
  );
}

function Faces({ show }: { show: Show }) {
  const { data, error, reload } = useLoad<AdminFacePhoto[]>(`/admin/face-photos?show=${show}`);

  return (
    <>
      <Notice error={error} />
      {!data && !error && <Loader />}
      {data?.length === 0 && <p>{FILTERS.find((filter) => filter.show === show)?.empty}</p>}
      <ul className={LIST}>
        {data?.map((face) => (
          <FaceCard key={face.id ?? `none-${face.employee_id}`} face={face} show={show} onDone={reload} />
        ))}
      </ul>
    </>
  );
}

export default function FacePhotosPage() {
  const [search, setSearch] = useSearchParams();
  const results = search.get("show") === "results";
  const show = FILTERS.find((filter) => filter.show === search.get("show"))?.show ?? "pending";

  return (
    <>
      <PageTitle>Face photos</PageTitle>
      {!results && (
        <p>
          Approve a photo only if you know this person and their whole face is clear. Check-ins are
          compared with it.
        </p>
      )}
      <div className="flex flex-wrap gap-2" role="group" aria-label="Filter face photos">
        {FILTERS.map((filter) => (
          <FilterChip
            key={filter.show}
            pressed={!results && filter.show === show}
            onClick={() => setSearch({ show: filter.show })}
          >
            {filter.label}
          </FilterChip>
        ))}
        <FilterChip pressed={results} onClick={() => setSearch({ show: "results" })}>
          Results
        </FilterChip>
      </div>
      {results ? <FaceResults /> : <Faces key={show} show={show} />}
    </>
  );
}

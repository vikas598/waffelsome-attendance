import { useEffect, useState } from "react";

import type { Today } from "../api/types";
import { useLoad } from "../components/hooks";
import { Notice } from "../components/ui";
import CheckIn from "./CheckIn";
import CheckOut from "./CheckOut";
import DaySummary from "./DaySummary";
import { formatDay, formatDuration } from "./format";
import HoursRing from "./HoursRing";
import Loader from "../components/Loader";

export default function TodayPanel() {
  const { data: today, error, reload } = useLoad<Today>("/me/today");
  const [faceMatched, setFaceMatched] = useState(false);

  // A phone often keeps this page open overnight.
  useEffect(() => {
    const refresh = () => {
      if (document.visibilityState === "visible") void reload();
    };
    document.addEventListener("visibilitychange", refresh);
    return () => document.removeEventListener("visibilitychange", refresh);
  }, [reload]);

  if (!today) return error ? <Notice error={error} /> : <Loader />;
  const { session } = today;

  return (
    <section
      className="overflow-hidden rounded-md border border-line bg-white shadow-sm"
      aria-label="Today"
    >
      <div className="bg-brand px-4 py-5 text-white">
        <h2 className="text-2xl font-bold text-white">{formatDay(today.attendance_date)}</h2>
        {today.outlet && (
          <p>
            {today.outlet.name}
            {today.required_minutes && `, ${formatDuration(today.required_minutes)} shift`}
          </p>
        )}
      </div>
      <div className="space-y-4 p-4">
        <Notice error={error} />
        {faceMatched && today.action === "check_out" && (
          <Notice done="Face matched. You are checked in." />
        )}
        {session && (
          <>
            {session.attendance_date !== today.attendance_date && (
              <p>Still checked in from {formatDay(session.attendance_date)}.</p>
            )}
            <HoursRing day={session} serverNow={today.server_now} />
            <DaySummary day={session} timeZone={today.timezone} />
          </>
        )}
        {today.on_leave && today.action === "check_in" && (
          <p>You are on approved leave today. If you check in, that leave day is not used up.</p>
        )}
        {today.blocked_reason && <p>{today.blocked_reason}</p>}
        {today.any_outlet && today.action !== "none" && (
          <p>You can {today.action === "check_in" ? "check in" : "check out"} at any outlet.</p>
        )}
        {today.action === "check_in" && (
          <CheckIn
            onDone={(matched) => {
              setFaceMatched(matched);
              return reload();
            }}
          />
        )}
        {today.action === "check_out" && <CheckOut onDone={reload} />}
      </div>
    </section>
  );
}

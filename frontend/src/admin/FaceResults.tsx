import { Link } from "react-router-dom";

import type { FaceCheckMode, FaceResults as Results } from "../api/types";
import { useLoad } from "../components/hooks";
import Loader from "../components/Loader";
import { Badge, CARD, LIST, Notice, ROW } from "../components/ui";

export const FACE_MODE: Record<FaceCheckMode, string> = {
  off: "Off",
  record: "Record only",
  on: "On",
};

/** Said wherever checking is switched on but cannot happen. */
export function NoFaceService() {
  return (
    <p role="alert" className="rounded-md bg-tint p-3">
      Amazon is not connected yet, so no faces are checked. Add the two AWS keys on the server.
    </p>
  );
}

const people = (count: number) => `${count} ${count === 1 ? "check-in" : "check-ins"}`;

/** How the matching has done, to decide when to switch it on and at which level. */
export default function FaceResults() {
  const { data, error } = useLoad<Results>("/admin/face-photos/results");
  if (error) return <Notice error={error} />;
  if (!data) return <Loader />;

  const { lowest_same: same, highest_different: different } = data;
  return (
    <>
      {!data.connected && <NoFaceService />}
      <section className={`${CARD} space-y-2`}>
        <h2 className="text-lg font-bold">Match level: {data.match_pct}%</h2>
        <p>
          Faces at least this alike count as the same person. Change it in{" "}
          <Link to="/admin/settings" className="underline">
            Settings
          </Link>
          .
        </p>
        {same === null && different === null ? (
          <p>Compare some photos in Attendance first. What you say there shows if the level is right.</p>
        ) : (
          <ul className="list-disc pl-5">
            {same !== null && <li>Lowest you marked as the same person: {same}%</li>}
            {different !== null && <li>Highest you marked as a different person: {different}%</li>}
          </ul>
        )}
      </section>
      <p>The last {data.days} days, by outlet:</p>
      {data.outlets.length === 0 && (
        <p>
          Nothing yet. Open an{" "}
          <Link to="/admin/outlets" className="underline">
            outlet
          </Link>{" "}
          and set its face check to Record only.
        </p>
      )}
      <ul className={LIST}>
        {data.outlets.map((outlet) => (
          <li key={outlet.outlet_id} className={`${ROW} space-y-2`}>
            <h3 className="flex flex-wrap items-center gap-2 font-bold">
              <Link to={`/admin/outlets/${outlet.outlet_id}`} className="underline">
                {outlet.outlet_name}
              </Link>
              <Badge tone={outlet.face_check === "on" ? "good" : "neutral"}>
                {FACE_MODE[outlet.face_check]}
              </Badge>
            </h3>
            <p>
              {outlet.matched} matched, {outlet.not_matched} not matched, {outlet.not_checked} not
              checked.
            </p>
            {outlet.wrongly_not_matched > 0 && (
              <p>{people(outlet.wrongly_not_matched)} not matched, but you said the same person.</p>
            )}
            {outlet.wrongly_matched > 0 && (
              <p className="font-semibold text-bad">
                {people(outlet.wrongly_matched)} matched, but you said a different person.
              </p>
            )}
            {outlet.to_review > 0 && (
              <p>{people(outlet.to_review)} waiting for you to compare in Attendance.</p>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

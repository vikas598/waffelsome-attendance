import { Link } from "react-router-dom";

import type { Outlet } from "../api/types";
import { useLoad } from "../components/hooks";
import { Notice, PageTitle } from "../components/ui";

const ADD_LINK = "inline-block rounded-md bg-syrup px-4 py-2 font-semibold text-white";

export default function OutletsPage() {
  const { data: outlets, error } = useLoad<Outlet[]>("/admin/outlets");

  return (
    <>
      <PageTitle
        action={
          outlets?.length ? (
            <Link to="new" className={ADD_LINK}>
              Add outlet
            </Link>
          ) : undefined
        }
      >
        Outlets
      </PageTitle>
      <Notice error={error} />
      {!outlets && !error && <p>Loading…</p>}
      {outlets?.length === 0 && (
        <div className="space-y-3 rounded-md bg-batter p-5">
          <p className="font-semibold">No outlets yet.</p>
          <p>Add your first outlet. Employees can be approved once one is active.</p>
          <Link to="new" className={ADD_LINK}>
            Add your first outlet
          </Link>
        </div>
      )}
      <ul className="divide-y divide-line">
        {outlets?.map((outlet) => (
          <li key={outlet.id} className="py-3">
            <Link to={String(outlet.id)} className="text-lg font-semibold underline">
              {outlet.name}
            </Link>
            {!outlet.is_active && <span className="ml-2 font-semibold text-bad">Inactive</span>}
            <p>{outlet.address}</p>
            <p className="text-sm opacity-80">
              Check-in within {outlet.radius_m} m. Employees: {outlet.employee_count}.
            </p>
          </li>
        ))}
      </ul>
    </>
  );
}

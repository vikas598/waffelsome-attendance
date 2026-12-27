import { Link } from "react-router-dom";

import type { Outlet } from "../api/types";
import { useLoad } from "../components/hooks";
import { Notice, PageTitle } from "../components/ui";
import OutletPrompt, { ADD_LINK } from "./OutletPrompt";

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
        <OutletPrompt title="No outlets yet." action="Add your first outlet" />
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

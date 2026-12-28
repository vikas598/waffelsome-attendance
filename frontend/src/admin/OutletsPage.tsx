import { Link } from "react-router-dom";

import type { Outlet } from "../api/types";
import { useLoad } from "../components/hooks";
import Icon from "../components/icons";
import { Badge, buttonClass, LIST, Notice, PageTitle, ROW } from "../components/ui";
import OutletPrompt from "./OutletPrompt";
import Loader from "../components/Loader";

export default function OutletsPage() {
  const { data: outlets, error } = useLoad<Outlet[]>("/admin/outlets");

  return (
    <>
      <PageTitle
        action={
          outlets?.length ? (
            <Link to="new" className={buttonClass()}>
              Add outlet
            </Link>
          ) : undefined
        }
      >
        Outlets
      </PageTitle>
      <Notice error={error} />
      {!outlets && !error && <Loader />}
      {outlets?.length === 0 && (
        <OutletPrompt title="No outlets yet." action="Add your first outlet" />
      )}
      <ul className={LIST}>
        {outlets?.map((outlet) => (
          <li key={outlet.id} className={`${ROW} flex items-start gap-3`}>
            <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-tint text-brand">
              <Icon name="store" />
            </span>
            <div className="min-w-0 space-y-1">
              <Link to={String(outlet.id)} className="text-lg font-semibold underline">
                {outlet.name}
              </Link>
              {!outlet.is_active && (
                <span className="ml-2">
                  <Badge tone="bad">Inactive</Badge>
                </span>
              )}
              <p>{outlet.address}</p>
              <p className="text-sm text-muted">
                Check-in within {outlet.radius_m} m. Employees: {outlet.employee_count}.
              </p>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}

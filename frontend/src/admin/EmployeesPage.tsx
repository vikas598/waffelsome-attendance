import { Link, useSearchParams } from "react-router-dom";

import type { EmployeeItem, Performance, Status } from "../api/types";
import { useLoad } from "../components/hooks";
import {
  FilterChip,
  Avatar,
  LIST,
  Notice,
  PageTitle,
  ROW,
  STATUS_LABEL,
  StatusText,
} from "../components/ui";
import Loader from "../components/Loader";
import { MonthPeek, PersonCard } from "./details";

const STATUSES: Status[] = ["pending", "active", "suspended", "deactivated", "rejected"];

export default function EmployeesPage() {
  const { data: employees, error } = useLoad<EmployeeItem[]>("/admin/employees");
  const [search, setSearch] = useSearchParams();
  // Without a month, the server answers for the current one.
  const month = useLoad<Performance>("/admin/performance");
  const figures = (id: number) => month.data?.rows.find((row) => row.employee_id === id);
  const selected = (search.get("status") as Status | null) ?? "pending";
  const shown = employees?.filter((employee) => employee.status === selected);

  return (
    <>
      <PageTitle>Employees</PageTitle>
      <div className="flex flex-wrap gap-2" role="group" aria-label="Filter by account status">
        {STATUSES.map((status) => (
          <FilterChip key={status} pressed={status === selected} onClick={() => setSearch({ status })}>
            {STATUS_LABEL[status]}{" "}
            {employees && employees.filter((item) => item.status === status).length}
          </FilterChip>
        ))}
      </div>
      <Notice error={error || month.error} />
      {!employees && !error && <Loader />}
      {shown?.length === 0 && (
        <p>
          {selected === "pending"
            ? "No one is waiting for approval. New staff register from the sign-in screen."
            : `No ${STATUS_LABEL[selected].toLowerCase()} accounts.`}
        </p>
      )}
      <ul className={LIST}>
        {shown?.map((employee) => (
          <li key={employee.id} className={`${ROW} flex flex-wrap items-center gap-3`}>
            <Avatar name={employee.full_name} src={employee.photo_url} />
            <div className="min-w-0 flex-1 basis-48">
              <Link to={String(employee.id)} className="text-lg font-semibold underline">
                {employee.full_name}
              </Link>
              <p className="text-sm break-words">
                {[employee.employee_code, employee.phone, employee.outlet_name]
                  .filter(Boolean)
                  .join(", ")}
              </p>
            </div>
            {figures(employee.id) && (
              <MonthPeek
                name={employee.full_name}
                card={<PersonCard person={figures(employee.id)} />}
              />
            )}
            <StatusText status={employee.status} />
          </li>
        ))}
      </ul>
    </>
  );
}

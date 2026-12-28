import { Link, useSearchParams } from "react-router-dom";

import type { EmployeeItem, Status } from "../api/types";
import { useLoad } from "../components/hooks";
import { CARD, FilterChip, Notice, PageTitle, STATUS_LABEL, StatusText } from "../components/ui";

const STATUSES: Status[] = ["pending", "active", "suspended", "deactivated", "rejected"];

export default function EmployeesPage() {
  const { data: employees, error } = useLoad<EmployeeItem[]>("/admin/employees");
  const [search, setSearch] = useSearchParams();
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
      <Notice error={error} />
      {!employees && !error && <p>Loading…</p>}
      {shown?.length === 0 && (
        <p>
          {selected === "pending"
            ? "No one is waiting for approval. New staff register from the sign-in screen."
            : `No ${STATUS_LABEL[selected].toLowerCase()} accounts.`}
        </p>
      )}
      <ul className="space-y-3">
        {shown?.map((employee) => (
          <li key={employee.id} className={`${CARD} space-y-1`}>
            <Link to={String(employee.id)} className="text-lg font-semibold underline">
              {employee.full_name}
            </Link>
            <p className="text-sm">
              {[employee.employee_code, employee.phone, employee.outlet_name]
                .filter(Boolean)
                .join(", ")}
            </p>
            <StatusText status={employee.status} />
          </li>
        ))}
      </ul>
    </>
  );
}

import { Link, useSearchParams } from "react-router-dom";

import type { EmployeeItem, Status } from "../api/types";
import { useLoad } from "../components/hooks";
import { Notice, PageTitle, STATUS_LABEL, StatusText } from "../components/ui";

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
          <button
            key={status}
            type="button"
            aria-pressed={status === selected}
            className={`min-h-11 rounded-md border px-3 font-semibold ${
              status === selected ? "border-syrup bg-syrup text-white" : "border-syrup/40"
            }`}
            onClick={() => setSearch({ status })}
          >
            {STATUS_LABEL[status]}{" "}
            {employees && employees.filter((item) => item.status === status).length}
          </button>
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
      <ul className="divide-y divide-line">
        {shown?.map((employee) => (
          <li key={employee.id} className="py-3">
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

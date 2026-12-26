import { Navigate, NavLink, Route, Routes } from "react-router-dom";

import { Shell } from "../components/Shell";
import AdminsPage from "./AdminsPage";
import EmployeeDetailPage from "./EmployeeDetailPage";
import EmployeesPage from "./EmployeesPage";
import OutletFormPage from "./OutletFormPage";
import OutletsPage from "./OutletsPage";
import ShiftsPage from "./ShiftsPage";

const SECTIONS = [
  { to: "/admin/outlets", label: "Outlets" },
  { to: "/admin/employees", label: "Employees" },
  { to: "/admin/shifts", label: "Shifts" },
  { to: "/admin/admins", label: "Admins" },
];

export default function HomePage() {
  const nav = (
    <nav className="border-b border-line">
      <ul className="mx-auto flex max-w-4xl overflow-x-auto px-2">
        {SECTIONS.map(({ to, label }) => (
          <li key={to}>
            <NavLink
              to={to}
              className={({ isActive }) =>
                `block border-b-4 px-3 py-3 font-semibold ${isActive ? "border-syrup" : "border-transparent"}`
              }
            >
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );

  return (
    <Shell wide nav={nav}>
      <Routes>
        <Route index element={<Navigate to="outlets" replace />} />
        <Route path="outlets" element={<OutletsPage />} />
        <Route path="outlets/new" element={<OutletFormPage />} />
        <Route path="outlets/:outletId" element={<OutletFormPage />} />
        <Route path="employees" element={<EmployeesPage />} />
        <Route path="employees/:employeeId" element={<EmployeeDetailPage />} />
        <Route path="shifts" element={<ShiftsPage />} />
        <Route path="admins" element={<AdminsPage />} />
        <Route path="*" element={<Navigate to="/admin" replace />} />
      </Routes>
    </Shell>
  );
}

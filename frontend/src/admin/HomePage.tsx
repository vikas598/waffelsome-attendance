import { Navigate, Route, Routes } from "react-router-dom";

import AlertList from "../components/AlertList";
import { useUnreadCount } from "../components/alerts";
import { NavTabs } from "../components/NavTabs";
import { Shell } from "../components/Shell";
import AdminsPage from "./AdminsPage";
import AttendancePage from "./AttendancePage";
import EmployeeDetailPage from "./EmployeeDetailPage";
import EmployeesPage from "./EmployeesPage";
import OutletFormPage from "./OutletFormPage";
import OutletsPage from "./OutletsPage";
import RequestsPage from "./RequestsPage";
import ShiftsPage from "./ShiftsPage";

const SECTIONS = [
  { to: "/admin/attendance", label: "Attendance" },
  { to: "/admin/requests", label: "Requests" },
  { to: "/admin/outlets", label: "Outlets" },
  { to: "/admin/employees", label: "Employees" },
  { to: "/admin/shifts", label: "Shifts" },
  { to: "/admin/admins", label: "Admins" },
];

export default function HomePage() {
  const unread = useUnreadCount();
  const nav = (
    <NavTabs wide tabs={[...SECTIONS, { to: "/admin/alerts", label: "Alerts", count: unread }]} />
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
        <Route path="attendance" element={<AttendancePage />} />
        <Route path="requests" element={<RequestsPage />} />
        <Route path="alerts" element={<AlertList />} />
        <Route path="*" element={<Navigate to="/admin" replace />} />
      </Routes>
    </Shell>
  );
}

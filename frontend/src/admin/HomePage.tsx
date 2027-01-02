import { Navigate, Route, Routes } from "react-router-dom";

import AlertList from "../components/AlertList";
import { useUnreadCount } from "../components/alerts";
import type { MenuGroup } from "../components/AppNav";
import ProfilePage from "../components/ProfilePage";
import { Shell } from "../components/Shell";
import AdminsPage from "./AdminsPage";
import AttendancePage from "./AttendancePage";
import DashboardPage from "./DashboardPage";
import EmployeeDetailPage from "./EmployeeDetailPage";
import EmployeesPage from "./EmployeesPage";
import FacePhotosPage from "./FacePhotosPage";
import OutletFormPage from "./OutletFormPage";
import OutletsPage from "./OutletsPage";
import PayrollPage from "./PayrollPage";
import PerformancePage from "./PerformancePage";
import RequestsPage from "./RequestsPage";
import SettingsPage from "./SettingsPage";
import ShiftsPage from "./ShiftsPage";

/** The bottom bar of a phone holds the daily ones; the rest are under More. */
const menuFor = (unread: number): MenuGroup[] => [
  {
    title: "Daily",
    items: [
      { to: "/admin/dashboard", label: "Dashboard", icon: "dashboard" },
      { to: "/admin/attendance", label: "Attendance", icon: "attendance" },
      { to: "/admin/requests", label: "Requests", icon: "requests" },
      { to: "/admin/alerts", label: "Alerts", icon: "bell", count: unread },
    ],
  },
  {
    title: "Reports",
    items: [
      { to: "/admin/performance", label: "Performance", icon: "chart", more: true },
      { to: "/admin/payroll", label: "Payroll", icon: "wallet", more: true },
    ],
  },
  {
    title: "People and places",
    items: [
      { to: "/admin/employees", label: "Employees", icon: "people", more: true },
      { to: "/admin/face-photos", label: "Face photos", icon: "face", more: true },
      { to: "/admin/outlets", label: "Outlets", icon: "store", more: true },
      { to: "/admin/shifts", label: "Shifts", icon: "clock", more: true },
      { to: "/admin/admins", label: "Admins", icon: "shield", more: true },
    ],
  },
  { items: [{ to: "/admin/settings", label: "Settings", icon: "settings", more: true }] },
];

export default function HomePage() {
  const unread = useUnreadCount();

  return (
    <Shell menu={menuFor(unread)}>
      <Routes>
        <Route index element={<Navigate to="dashboard" replace />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="performance" element={<PerformancePage />} />
        <Route path="payroll" element={<PayrollPage />} />
        <Route path="outlets" element={<OutletsPage />} />
        <Route path="outlets/new" element={<OutletFormPage />} />
        <Route path="outlets/:outletId" element={<OutletFormPage />} />
        <Route path="employees" element={<EmployeesPage />} />
        <Route path="employees/:employeeId" element={<EmployeeDetailPage />} />
        <Route path="face-photos" element={<FacePhotosPage />} />
        <Route path="shifts" element={<ShiftsPage />} />
        <Route path="admins" element={<AdminsPage />} />
        <Route path="attendance" element={<AttendancePage />} />
        <Route path="requests" element={<RequestsPage />} />
        <Route path="settings/*" element={<SettingsPage />} />
        <Route path="alerts" element={<AlertList />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="*" element={<Navigate to="/admin" replace />} />
      </Routes>
    </Shell>
  );
}

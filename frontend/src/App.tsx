import { Navigate, Route, Routes } from "react-router-dom";

import AdminHomePage from "./admin/HomePage";
import { AuthProvider, RequireUser } from "./components/auth";
import ChangePasswordPage from "./components/ChangePasswordPage";
import LoginPage from "./components/LoginPage";
import ProfilePage from "./components/ProfilePage";
import RegisterPage from "./components/RegisterPage";
import AlertsPage from "./employee/AlertsPage";
import EmployeeShell from "./employee/EmployeeShell";
import FacePhotoPage from "./employee/FacePhotoPage";
import FixPage from "./employee/FixPage";
import HistoryPage from "./employee/HistoryPage";
import EmployeeHomePage from "./employee/HomePage";
import LeavePage from "./employee/LeavePage";
import SalaryPage from "./employee/SalaryPage";

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/change-password" element={<ChangePasswordPage />} />
        <Route
          path="/"
          element={
            <RequireUser role="employee">
              <EmployeeHomePage />
            </RequireUser>
          }
        />
        <Route
          path="/history"
          element={
            <RequireUser role="employee">
              <HistoryPage />
            </RequireUser>
          }
        />
        <Route
          path="/salary"
          element={
            <RequireUser role="employee">
              <SalaryPage />
            </RequireUser>
          }
        />
        <Route
          path="/leave"
          element={
            <RequireUser role="employee">
              <LeavePage />
            </RequireUser>
          }
        />
        <Route
          path="/fix"
          element={
            <RequireUser role="employee">
              <FixPage />
            </RequireUser>
          }
        />
        <Route
          path="/alerts"
          element={
            <RequireUser role="employee">
              <AlertsPage />
            </RequireUser>
          }
        />
        <Route
          path="/face-photo"
          element={
            <RequireUser role="employee">
              <FacePhotoPage />
            </RequireUser>
          }
        />
        <Route
          path="/profile"
          element={
            <RequireUser role="employee">
              <EmployeeShell>
                <ProfilePage />
              </EmployeeShell>
            </RequireUser>
          }
        />
        <Route
          path="/admin/*"
          element={
            <RequireUser role="admin">
              <AdminHomePage />
            </RequireUser>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthProvider>
  );
}

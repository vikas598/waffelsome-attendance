import { Navigate, Route, Routes } from "react-router-dom";

import AdminHomePage from "./admin/HomePage";
import { AuthProvider, RequireUser } from "./components/auth";
import ChangePasswordPage from "./components/ChangePasswordPage";
import LoginPage from "./components/LoginPage";
import RegisterPage from "./components/RegisterPage";
import HistoryPage from "./employee/HistoryPage";
import EmployeeHomePage from "./employee/HomePage";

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

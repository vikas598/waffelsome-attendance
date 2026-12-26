import { Navigate, Route, Routes } from "react-router-dom";

import AdminHomePage from "./admin/HomePage";
import EmployeeHomePage from "./employee/HomePage";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<EmployeeHomePage />} />
      <Route path="/admin" element={<AdminHomePage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

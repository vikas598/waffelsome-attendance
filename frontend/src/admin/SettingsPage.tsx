import { Route, Routes } from "react-router-dom";

import { NavTabs } from "../components/NavTabs";
import AuditLogPage from "./AuditLogPage";
import RulesPage from "./RulesPage";
import SheetSyncPage from "./SheetSyncPage";

const PARTS = [
  { to: "/admin/settings", label: "Rules", end: true },
  { to: "/admin/settings/sync", label: "Sheet sync" },
  { to: "/admin/settings/audit", label: "Audit log" },
];

export default function SettingsPage() {
  return (
    <>
      <NavTabs wide tabs={PARTS} />
      <Routes>
        <Route index element={<RulesPage />} />
        <Route path="sync" element={<SheetSyncPage />} />
        <Route path="audit" element={<AuditLogPage />} />
      </Routes>
    </>
  );
}

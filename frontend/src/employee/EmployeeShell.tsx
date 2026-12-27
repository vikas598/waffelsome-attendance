import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";

import { useUnreadCount } from "../components/alerts";
import { useAuth } from "../components/auth";
import { NavTabs } from "../components/NavTabs";
import { Shell } from "../components/Shell";

function Nav() {
  const unread = useUnreadCount();
  return (
    <NavTabs
      tabs={[
        { to: "/", label: "Today", end: true },
        { to: "/history", label: "History" },
        { to: "/leave", label: "Leave" },
        { to: "/fix", label: "Fix" },
        { to: "/alerts", label: "Alerts", count: unread },
      ]}
    />
  );
}

/** The screens of an approved employee. Anyone else is sent to their account page. */
export default function EmployeeShell({ children }: { children: ReactNode }) {
  const { me } = useAuth();
  if (me && me.status !== "active") return <Navigate to="/" replace />;
  return <Shell nav={<Nav />}>{children}</Shell>;
}

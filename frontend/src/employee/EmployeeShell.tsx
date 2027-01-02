import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";

import { useUnreadCount } from "../components/alerts";
import type { MenuGroup } from "../components/AppNav";
import { useAuth } from "../components/auth";
import { Shell } from "../components/Shell";

/** The screens of an approved employee. Anyone else is sent to their account page. */
export default function EmployeeShell({ children }: { children: ReactNode }) {
  const { me } = useAuth();
  const unread = useUnreadCount();
  if (me && me.status !== "active") return <Navigate to="/" replace />;

  const menu: MenuGroup[] = [
    {
      items: [
        { to: "/", label: "Today", icon: "home", end: true },
        { to: "/history", label: "History", icon: "calendar" },
        { to: "/salary", label: "Salary", icon: "wallet" },
        { to: "/leave", label: "Leave", icon: "leave" },
        { to: "/fix", label: "Fix", icon: "fix" },
        { to: "/alerts", label: "Alerts", icon: "bell", count: unread },
      ],
    },
  ];
  return <Shell menu={menu}>{children}</Shell>;
}

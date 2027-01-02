import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { useUnreadCount } from "../components/alerts";
import type { MenuGroup } from "../components/AppNav";
import { useAuth } from "../components/auth";
import Loader from "../components/Loader";
import { Shell } from "../components/Shell";
import { useFacePhotoNeeded } from "./useFacePhotoNeeded";

/** Open without a face photo: sending it, and the page with Password and Sign out. */
const ALWAYS_OPEN = ["/face-photo", "/profile"];

/** The screens of an approved employee. Anyone else is sent to their account page. */
export default function EmployeeShell({ children }: { children: ReactNode }) {
  const { me } = useAuth();
  const unread = useUnreadCount();
  const { pathname } = useLocation();
  const faceNeeded = useFacePhotoNeeded(me);
  if (me && me.status !== "active") return <Navigate to="/" replace />;
  if (faceNeeded !== false) {
    if (ALWAYS_OPEN.includes(pathname)) return <Shell>{children}</Shell>;
    if (faceNeeded) return <Navigate to="/face-photo" replace />;
    return (
      <Shell>
        <Loader />
      </Shell>
    );
  }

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

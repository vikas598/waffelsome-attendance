import { useEffect } from "react";

import type { Alert } from "../api/types";
import { useLoad } from "./hooks";

/** Sent when alerts are read, so the count in the menu follows. */
export const ALERTS_CHANGED = "alerts-changed";

export function useUnreadCount(): number {
  const { data, reload } = useLoad<Alert[]>("/notifications");

  useEffect(() => {
    const refresh = () => {
      if (document.visibilityState === "visible") void reload();
    };
    window.addEventListener(ALERTS_CHANGED, refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      window.removeEventListener(ALERTS_CHANGED, refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [reload]);

  return data?.filter((alert) => !alert.read_at).length ?? 0;
}

/** The page an alert is about, or null if there is none to open. */
export function alertPage({ type, data }: Alert): string | null {
  // The app on a phone can be newer than the server, which did not always send this.
  if (!data) return null;
  const { employee_id: employee, leave_request_id: leave, correction_id: correction, date } = data;
  switch (type) {
    // For admins.
    case "registration_pending":
      return `/admin/employees/${data.user_id}`;
    case "leave_requested":
      return `/admin/requests#leave-${leave}`;
    case "leave_cancelled":
      return `/admin/requests?status=cancelled#leave-${leave}`;
    case "correction_requested":
      return `/admin/requests#correction-${correction}`;
    case "missed_checkout":
    case "leave_day_returned":
    case "face_not_matched":
    case "fake_location":
    case "location_refused": {
      const page = `/admin/attendance?employee_id=${employee}`;
      // Alerts from before 2 January 2027 do not say which day.
      return typeof date === "string" ? `${page}&month=${date.slice(0, 7)}&day=${date}` : page;
    }
    case "face_photo":
      // An admin is told whose it is. An employee only hears about their own.
      return employee ? "/admin/face-photos" : "/face-photo";
    case "sheet_sync_failed":
      return "/admin/settings/sync";
    // For employees.
    case "leave_approved":
    case "leave_rejected":
      return `/leave#leave-${leave}`;
    case "correction_approved":
    case "correction_rejected":
      return `/fix#correction-${correction}`;
    case "any_outlet_changed":
      return "/";
    default:
      return null;
  }
}

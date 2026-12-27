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

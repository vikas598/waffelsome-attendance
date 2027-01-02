import { useNavigate } from "react-router-dom";

import { api } from "../api/client";
import type { Alert } from "../api/types";
import { alertPage, ALERTS_CHANGED } from "./alerts";
import { useAction, useLoad } from "./hooks";
import Icon from "./icons";
import Loader from "./Loader";
import { Button, LIST, Notice, PageTitle } from "./ui";

/** Unread alerts. Tapping one opens what it is about and takes it off the list. */
export default function AlertList() {
  const { data, error, reload } = useLoad<Alert[]>("/notifications");
  const action = useAction();
  const navigate = useNavigate();
  const alerts = data?.filter((alert) => !alert.read_at);

  const clear = (ids: number[]) =>
    action.run(async () => {
      for (const id of ids) await api(`/notifications/${id}/read`, { method: "POST" });
      window.dispatchEvent(new Event(ALERTS_CHANGED));
    });

  const open = async (alert: Alert) => {
    const page = alertPage(alert);
    if (!(await clear([alert.id]))) return;
    if (page) void navigate(page);
    else await reload();
  };

  const clearAll = async (ids: number[]) => {
    await clear(ids);
    // Also after a failure, as some may have gone.
    await reload();
  };

  return (
    <>
      <PageTitle
        action={
          alerts &&
          alerts.length > 0 && (
            <Button
              variant="plain"
              disabled={action.busy}
              onClick={() => void clearAll(alerts.map((alert) => alert.id))}
            >
              Clear all
            </Button>
          )
        }
      >
        Alerts
      </PageTitle>
      <Notice error={error || action.error} />
      {!alerts && !error && <Loader />}
      {alerts?.length === 0 && <p>No new alerts.</p>}
      <ul className={LIST}>
        {alerts?.map((alert) => (
          <li key={alert.id} className="row">
            <button
              type="button"
              disabled={action.busy}
              className="press flex w-full cursor-pointer items-center justify-between gap-3 border-l-4 border-l-brand p-4 text-left hover:bg-cream"
              onClick={() => void open(alert)}
            >
              <span>
                <span className="block font-bold">{alert.message}</span>
                <span className="block text-sm text-muted">
                  {new Date(alert.created_at).toLocaleString("en-IN", {
                    day: "numeric",
                    month: "short",
                    hour: "numeric",
                    minute: "2-digit",
                    timeZone: "Asia/Kolkata",
                  })}
                </span>
              </span>
              {alertPage(alert) && (
                <span className="shrink-0 -rotate-90 text-brand">
                  <Icon name="down" />
                </span>
              )}
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}

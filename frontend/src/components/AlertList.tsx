import { api } from "../api/client";
import type { Alert } from "../api/types";
import { ALERTS_CHANGED } from "./alerts";
import { useAction, useLoad } from "./hooks";
import { Button, LIST, Notice, PageTitle, ROW } from "./ui";
import Loader from "./Loader";

export default function AlertList() {
  const { data: alerts, error, reload } = useLoad<Alert[]>("/notifications");
  const action = useAction();

  const markRead = (ids: number[]) =>
    action.run(async () => {
      for (const id of ids) await api(`/notifications/${id}/read`, { method: "POST" });
      await reload();
      window.dispatchEvent(new Event(ALERTS_CHANGED));
    });

  const unread = alerts?.filter((alert) => !alert.read_at) ?? [];

  return (
    <>
      <PageTitle
        action={
          unread.length > 1 && (
            <Button
              variant="plain"
              disabled={action.busy}
              onClick={() => void markRead(unread.map((alert) => alert.id))}
            >
              Mark all read
            </Button>
          )
        }
      >
        Alerts
      </PageTitle>
      <Notice error={error || action.error} />
      {!alerts && !error && <Loader />}
      {alerts?.length === 0 && <p>No alerts yet.</p>}
      <ul className={LIST}>
        {alerts?.map((alert) => (
          <li
            key={alert.id}
            className={`${ROW} flex items-start justify-between gap-3 border-l-4 ${
              alert.read_at ? "border-l-transparent" : "border-l-brand"
            }`}
          >
            <div>
              <p className={alert.read_at ? "" : "font-bold"}>{alert.message}</p>
              <p className="text-sm text-muted">
                {new Date(alert.created_at).toLocaleString("en-IN", {
                  day: "numeric",
                  month: "short",
                  hour: "numeric",
                  minute: "2-digit",
                  timeZone: "Asia/Kolkata",
                })}
              </p>
            </div>
            {!alert.read_at && (
              <Button
                variant="plain"
                disabled={action.busy}
                onClick={() => void markRead([alert.id])}
              >
                Read
              </Button>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

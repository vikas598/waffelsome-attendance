import { api } from "../api/client";
import type { SheetSync } from "../api/types";
import { useAction, useLoad } from "../components/hooks";
import { Button, LIST, Notice, PageTitle, ROW } from "../components/ui";
import { formatDateTime } from "../employee/format";
import Loader from "../components/Loader";

export default function SheetSyncPage() {
  const { data, error, reload, setData } = useLoad<SheetSync>("/admin/sync-jobs");
  const action = useAction();

  const retry = (id: number) =>
    action.run(async () => {
      setData(await api<SheetSync>(`/admin/sync-jobs/${id}/retry`, { method: "POST" }));
    }, "Queued again.");

  return (
    <>
      <PageTitle
        action={
          <Button variant="plain" disabled={action.busy} onClick={() => void reload()}>
            Refresh
          </Button>
        }
      >
        Sheet sync
      </PageTitle>
      <Notice error={error || action.error} done={action.done} />
      {!data && !error && <Loader />}
      {data && (
        <>
          <p>
            {data.connected
              ? "Connected to the Google Sheet."
              : "No Google Sheet is set up, so changes wait here."}
          </p>
          <p>
            <span className="font-semibold">{data.waiting}</span> waiting,{" "}
            <span className={data.failed ? "font-semibold text-bad" : "font-semibold"}>
              {data.failed}
            </span>{" "}
            failed.
          </p>
          <ul className={LIST}>
            {data.jobs.map((job) => (
              <li key={job.id} className={`${ROW} flex flex-wrap items-start justify-between gap-3`}>
                <div>
                  <p className="font-semibold">
                    {job.tab}, record {job.record_key}
                  </p>
                  <p className={job.status === "failed" ? "font-semibold text-bad" : ""}>
                    {job.status === "failed" ? "Failed" : "Waiting"}
                    {job.attempts > 0 && ` after ${job.attempts} of 5 tries`}
                  </p>
                  {job.last_error && <p className="text-sm">{job.last_error}</p>}
                  {job.last_attempt_at && (
                    <p className="text-sm text-muted">
                      Last tried {formatDateTime(job.last_attempt_at, "Asia/Kolkata")}
                    </p>
                  )}
                </div>
                {job.status === "failed" && (
                  <Button variant="plain" disabled={action.busy} onClick={() => void retry(job.id)}>
                    Retry
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}

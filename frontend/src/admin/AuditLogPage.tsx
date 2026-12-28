import { useSearchParams } from "react-router-dom";

import type { AuditEntry, AuditLog } from "../api/types";
import DateFilter from "../components/DateFilter";
import { useLoad } from "../components/hooks";
import { Button, CARD, LIST, Notice, PageTitle, ROW, Select } from "../components/ui";
import { formatDateTime } from "../employee/format";
import Loader from "../components/Loader";

/** "paid_leaves_per_month" reads as "Paid leaves per month". */
function words(name: string): string {
  const text = name.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function Values({ title, values }: { title: string; values: Record<string, unknown> | null }) {
  if (!values) return null;
  return (
    <div>
      <p className="font-semibold">{title}</p>
      <ul>
        {Object.entries(values).map(([name, value]) => (
          <li key={name} className="break-words">
            {words(name)}: {typeof value === "string" ? value : JSON.stringify(value)}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Entry({ entry }: { entry: AuditEntry }) {
  return (
    <li className={`${ROW} space-y-1`}>
      <h3 className="font-bold">{words(entry.action)}</h3>
      <p className="text-sm">
        {entry.actor_name ?? "System"}, {formatDateTime(entry.created_at, "Asia/Kolkata")},{" "}
        {entry.entity.replaceAll("_", " ")} {entry.entity_id}
      </p>
      {entry.reason && <p>Reason: {entry.reason}</p>}
      {(entry.before || entry.after) && (
        <details className="text-sm">
          <summary className="cursor-pointer py-2 underline">What changed</summary>
          <div className="space-y-2">
            <Values title="Before" values={entry.before} />
            <Values title="After" values={entry.after} />
          </div>
        </details>
      )}
    </li>
  );
}

export default function AuditLogPage() {
  const [search, setSearch] = useSearchParams();
  const { data, error } = useLoad<AuditLog>(`/admin/audit-logs?${search}`);

  const value = (name: string) => search.get(name) ?? "";
  const page = Number(value("page") || 1);
  const pages = data ? Math.ceil(data.total / data.page_size) : 1;

  /** Changes a filter and goes back to the first page. */
  const change = (name: string, chosen: string) => {
    const next = new URLSearchParams(search);
    next.delete("page");
    if (chosen) next.set(name, chosen);
    else next.delete(name);
    setSearch(next, { replace: true });
  };
  const goTo = (number: number) => {
    const next = new URLSearchParams(search);
    next.set("page", String(number));
    setSearch(next);
  };

  return (
    <>
      <PageTitle>Audit log</PageTitle>
      <div className={`${CARD} grid gap-3 sm:grid-cols-2`}>
        <Select
          label="Done by"
          value={value("actor_id")}
          onChange={(event) => change("actor_id", event.target.value)}
        >
          <option value="">Anyone</option>
          {data?.actors.map((actor) => (
            <option key={actor.id} value={actor.id}>
              {actor.name}
            </option>
          ))}
        </Select>
        <Select
          label="Action"
          value={value("action")}
          onChange={(event) => change("action", event.target.value)}
        >
          <option value="">Any action</option>
          {data?.actions.map((action) => (
            <option key={action} value={action}>
              {words(action)}
            </option>
          ))}
        </Select>
        <DateFilter label="From" value={value("from")} onPick={(date) => change("from", date)} />
        <DateFilter label="To" value={value("to")} onPick={(date) => change("to", date)} />
      </div>

      <Notice error={error} />
      {!data && !error && <Loader />}
      {data?.items.length === 0 && <p>Nothing matches.</p>}
      <ul className={LIST}>
        {data?.items.map((entry) => <Entry key={entry.id} entry={entry} />)}
      </ul>
      {pages > 1 && (
        <div className="flex items-center justify-between gap-3">
          <Button variant="plain" disabled={page <= 1} onClick={() => goTo(page - 1)}>
            Previous page
          </Button>
          <span>
            Page {page} of {pages}
          </span>
          <Button variant="plain" disabled={page >= pages} onClick={() => goTo(page + 1)}>
            Next page
          </Button>
        </div>
      )}
    </>
  );
}

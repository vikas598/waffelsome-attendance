import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import type { Dashboard } from "../api/types";
import { usePolling } from "../components/hooks";
import Icon, { type IconName } from "../components/icons";
import Loader from "../components/Loader";
import MonthNav from "../components/MonthNav";
import Peek from "../components/Peek";
import { CARD, Notice, PageTitle } from "../components/ui";
import { useCountUp } from "../components/useCountUp";
import { useMonthly } from "../components/useMonthly";
import { formatDay } from "../employee/format";
import { CheckedIn, EntriesWaiting, LeaveWaiting, WaitingForApproval } from "./details";
import MonthCharts from "./MonthCharts";
import OutletPrompt from "./OutletPrompt";

/**
 * A figure with its icon. With names behind it, it opens them; otherwise, with an address, it
 * opens that screen.
 */
function Count({ label, value, to, icon, names, wide = false }: {
  label: string;
  value: number;
  to?: string;
  icon: IconName;
  names?: ReactNode;
  /** The icon, words and number in one line. */
  wide?: boolean;
}) {
  const shown = useCountUp(value);
  const content = (
    <>
      <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-tint text-brand transition-colors group-hover:bg-brand group-hover:text-white">
        <Icon name={icon} />
      </span>
      <span className={wide ? "flex-1" : "order-last text-sm"}>{label}</span>
      <span className="text-3xl font-bold tabular-nums">{shown}</span>
    </>
  );
  const box = `${CARD} group flex h-full w-full gap-2 rounded-xl! ${
    wide ? "items-center gap-3!" : "flex-col items-start"
  }`;
  const lively = `${box} transition-[border-color,box-shadow,transform] duration-200 hover:border-brand hover:shadow-md active:scale-[0.98]`;

  return (
    <li>
      {names && value > 0 ? (
        <Peek label={label} card={names} className={lively}>
          {content}
        </Peek>
      ) : to ? (
        <Link to={to} className={lively}>
          {content}
        </Link>
      ) : (
        <div className={box}>{content}</div>
      )}
    </li>
  );
}

export default function DashboardPage() {
  const { data, error, reload, month, current, setMonth } =
    useMonthly<Dashboard>("/admin/dashboard");
  usePolling(reload, 30_000);
  const today = data?.today;

  return (
    <>
      <PageTitle>Dashboard</PageTitle>
      <Notice error={error} />
      {!data && !error && <Loader />}
      {data && today && (
        <>
          {today.active_outlets === 0 && (
            <OutletPrompt title="No active outlet yet." action="Add an outlet" />
          )}
          <section className="space-y-3">
            <h2 className="text-lg font-bold">Today, {formatDay(today.date)}</h2>
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
              <Count
                icon="attendance"
                label="Checked in"
                value={today.present}
                to="/admin/attendance"
                names={<CheckedIn />}
              />
              <Count icon="clock" label="Not in yet" value={today.not_in} />
              <Count icon="leave" label="On leave" value={today.on_leave} />
              <Count
                icon="people"
                label="Active employees"
                value={today.employees}
                to="/admin/employees?status=active"
              />
              <Count
                icon="store"
                label="Active outlets"
                value={today.active_outlets}
                to="/admin/outlets"
              />
            </ul>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-bold">Needs your attention</h2>
            <ul className="grid gap-3 sm:grid-cols-3">
              <Count
                wide
                icon="people"
                label="Waiting for approval"
                value={today.pending_approvals}
                to="/admin/employees?status=pending"
                names={<WaitingForApproval />}
              />
              <Count
                wide
                icon="leave"
                label="Leave requests"
                value={today.pending_leaves}
                to="/admin/requests"
                names={<LeaveWaiting />}
              />
              <Count
                wide
                icon="fix"
                label="Missed entry requests"
                value={today.pending_corrections}
                to="/admin/requests"
                names={<EntriesWaiting />}
              />
            </ul>
          </section>

          {current && <MonthNav month={month} current={current} onChange={setMonth} />}
          <MonthCharts key={data.month} data={data} />
        </>
      )}
    </>
  );
}

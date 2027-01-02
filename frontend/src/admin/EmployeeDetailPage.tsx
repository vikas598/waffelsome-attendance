import { useId, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";

import { api } from "../api/client";
import type { EmployeeDetail, Outlet, ShiftPolicy } from "../api/types";
import { useAction, useLoad } from "../components/hooks";
import Icon, { type IconName } from "../components/icons";
import { PASSWORD_HINT } from "../components/RegisterPage";
import {
  Button,
  CARD,
  COLUMN,
  Field,
  Avatar,
  Notice,
  PageTitle,
  Select,
  SPLIT,
  StatusText,
} from "../components/ui";
import Loader from "../components/Loader";

type Props = {
  employee: EmployeeDetail;
  outlets: Outlet[];
  shifts: ShiftPolicy[];
  /** Sends one change and shows the reloaded record. */
  change: (path: string, body?: unknown, method?: "POST" | "PATCH" | "DELETE") => Promise<void>;
};

export default function EmployeeDetailPage() {
  const { employeeId } = useParams();
  const employee = useLoad<EmployeeDetail>(`/admin/employees/${employeeId}`);
  const outlets = useLoad<Outlet[]>("/admin/outlets");
  const shifts = useLoad<ShiftPolicy[]>("/admin/shift-policies");
  // Leave that a move pushed over an outlet's limit.
  const [warnings, setWarnings] = useState<string[]>([]);

  const loadError = employee.error || outlets.error || shifts.error;
  if (loadError) return <Notice error={loadError} />;
  if (!employee.data || !outlets.data || !shifts.data) return <Loader />;

  const data = employee.data;
  const props: Props = {
    employee: data,
    outlets: outlets.data.filter((outlet) => outlet.is_active),
    shifts: shifts.data,
    change: async (path, body, method = "POST") => {
      const result = await api<{ warnings?: string[] }>(path, { method, body });
      setWarnings(result.warnings ?? []);
      await employee.reload();
    },
  };
  const current = data.status === "active" || data.status === "suspended";

  return (
    <div className="space-y-6" key={data.id}>
      <Link to="/admin/employees" className="underline">
        All employees
      </Link>
      <PageTitle>{data.full_name}</PageTitle>
      {warnings.length > 0 && (
        <div role="alert" className="rounded-md border-l-4 border-warn bg-tint px-3 py-2">
          {warnings.map((warning) => (
            <p key={warning}>{warning}</p>
          ))}
        </div>
      )}
      <div className={SPLIT}>
        <div className={COLUMN}>
          <section className={`${CARD} flex flex-wrap items-start gap-3`}>
            <Avatar name={data.full_name} src={data.photo_url} size="size-24 text-2xl" />
            <div className="min-w-0 flex-1 space-y-2">
              <p>
                <StatusText status={data.status} />
                <span className="ml-3">
                  {[data.employee_code, data.phone, data.outlet_name].filter(Boolean).join(", ")}
                </span>
              </p>
              {data.joining_date && (
                <p className="text-sm">
                  Joined {data.joining_date}.{data.left_on && ` Left ${data.left_on}.`}
                </p>
              )}
              {data.status === "rejected" && <p>This registration was rejected.</p>}
            </div>
            {data.employee_code && (
              <Link
                to={`/admin/attendance?employee_id=${data.id}`}
                className={`${ACTION} w-full border-line bg-white hover:bg-tint`}
              >
                <Icon name="attendance" className="size-5 shrink-0 text-brand" />
                <span className="flex-1">Attendance calendar</span>
                <Icon name="down" className="size-4 shrink-0 -rotate-90 text-muted" />
              </Link>
            )}
          </section>
          {current && (
            <>
              <OutletSection {...props} />
              <ShiftSection {...props} />
              <SalarySection {...props} />
            </>
          )}
        </div>
        <div className={COLUMN}>
          {data.status === "pending" && <Approval {...props} />}
          {(current || data.status === "deactivated") && (
            <>
              <AccountSection {...props} />
              <StatusSection {...props} />
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className={`${CARD} space-y-3`}>
      <h2 className="text-lg font-bold">{title}</h2>
      {children}
    </section>
  );
}

const ACTION =
  "press flex min-h-12 items-center gap-3 rounded-md border px-4 py-2 text-left font-semibold";

type Choice = { label: string; icon: IconName; form: ReactNode };

/** Buttons for what can be changed. Each opens its form below, one at a time. */
function Actions({ choices }: { choices: Choice[] }) {
  const [open, setOpen] = useState("");
  const panel = useId();
  const chosen = choices.find((choice) => choice.label === open);

  return (
    <div className="space-y-3">
      <div className="grid gap-2 sm:grid-cols-[repeat(auto-fit,minmax(13rem,1fr))]">
        {choices.map(({ label, icon }) => (
          <button
            key={label}
            type="button"
            aria-expanded={label === open}
            aria-controls={label === open ? panel : undefined}
            onClick={() => setOpen(label === open ? "" : label)}
            className={`${ACTION} ${
              label === open ? "border-brand bg-tint" : "border-line bg-white hover:bg-tint"
            }`}
          >
            <Icon name={icon} className="size-5 shrink-0 text-brand" />
            <span className="flex-1">{label}</span>
            <Icon
              name="down"
              className={`size-4 shrink-0 text-muted ${label === open ? "rotate-180" : ""}`}
            />
          </button>
        ))}
      </div>
      {chosen && (
        <section
          id={panel}
          aria-label={chosen.label}
          className="space-y-3 rounded-md border border-line bg-cream p-4"
        >
          {chosen.form}
        </section>
      )}
    </div>
  );
}

function OutletOptions({ outlets }: { outlets: Outlet[] }) {
  return (
    <>
      <option value="">Choose an outlet</option>
      {outlets.map((outlet) => (
        <option key={outlet.id} value={outlet.id}>
          {outlet.name}
        </option>
      ))}
    </>
  );
}

function ShiftOptions({ shifts, blank }: { shifts: ShiftPolicy[]; blank: string }) {
  return (
    <>
      <option value="">{blank}</option>
      {shifts.map((shift) => (
        <option key={shift.id} value={shift.id}>
          {shift.name}
        </option>
      ))}
    </>
  );
}

function Approval({ employee, outlets, shifts, change }: Props) {
  const approve = useAction();
  const reject = useAction();
  const [outlet, setOutlet] = useState("");
  const [joined, setJoined] = useState(employee.today);
  const [shift, setShift] = useState("");
  const [salary, setSalary] = useState("");
  const [reason, setReason] = useState("");
  const base = `/admin/employees/${employee.id}`;

  return (
    <>
      <Section title="Approve">
        {outlets.length === 0 ? (
          <p className="rounded-md bg-tint p-3">
            There is no active outlet yet.{" "}
            <Link to="/admin/outlets/new" className="font-semibold underline">
              Add an outlet
            </Link>{" "}
            before approving employees.
          </p>
        ) : (
          <form
            className="space-y-3"
            onSubmit={approve.submit(() =>
              change(`${base}/approve`, {
                outlet_id: Number(outlet),
                joining_date: joined,
                shift_policy_id: shift ? Number(shift) : null,
                monthly_salary: salary,
              }),
            )}
          >
            <p>Check that {employee.phone} belongs to this person before you approve.</p>
            <Select
              label="Outlet"
              required
              value={outlet}
              onChange={(event) => setOutlet(event.target.value)}
            >
              <OutletOptions outlets={outlets} />
            </Select>
            <Field
              label="Joining date"
              type="date"
              required
              value={joined}
              onChange={(event) => setJoined(event.target.value)}
            />
            <Select label="Shift" value={shift} onChange={(event) => setShift(event.target.value)}>
              <ShiftOptions shifts={shifts} blank="Use the outlet's or default shift" />
            </Select>
            {shifts.length === 0 && (
              <p>
                <Link to="/admin/shifts" className="font-semibold underline">
                  Add a shift
                </Link>{" "}
                first, so there is one to fall back on.
              </p>
            )}
            <Field
              label="Monthly salary in rupees"
              type="number"
              min={0}
              step="0.01"
              required
              value={salary}
              onChange={(event) => setSalary(event.target.value)}
            />
            <Notice error={approve.error} />
            <Button type="submit" disabled={approve.busy}>
              Approve
            </Button>
          </form>
        )}
      </Section>
      <Section title="Reject">
        <form
          className="space-y-3"
          onSubmit={reject.submit(() => change(`${base}/reject`, { reason }))}
        >
          <Field
            label="Reason"
            required
            maxLength={500}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
          <Notice error={reject.error} />
          <Button type="submit" variant="danger" disabled={reject.busy}>
            Reject
          </Button>
        </form>
      </Section>
    </>
  );
}

function OutletSection({ employee, outlets, change }: Props) {
  const transfer = useAction();
  const cover = useAction();
  const removal = useAction();
  const anywhere = useAction();
  const [to, setTo] = useState("");
  const [from, setFrom] = useState(employee.today);
  const [at, setAt] = useState("");
  const [start, setStart] = useState(employee.today);
  const [end, setEnd] = useState(employee.today);
  const base = `/admin/employees/${employee.id}`;

  return (
    <Section title="Outlet">
      <ul className="space-y-1">
        {employee.assignments.map((row) => (
          <li key={row.id}>
            <span className="font-semibold">{row.outlet_name}</span>
            {row.is_temporary ? " (temporary cover)" : ""}, from {row.start_date}
            {row.end_date ? ` to ${row.end_date}` : ""}
            {row.is_temporary && row.start_date > employee.today && (
              <button
                type="button"
                className="ml-3 min-h-9 text-bad underline"
                disabled={removal.busy}
                onClick={() =>
                  void removal.run(() =>
                    change(`/admin/temporary-assignments/${row.id}`, undefined, "DELETE"),
                  )
                }
              >
                Remove
              </button>
            )}
          </li>
        ))}
      </ul>
      <Notice error={removal.error} />
      <div>
        <label className="flex min-h-11 items-center gap-3 font-semibold">
          <input
            type="checkbox"
            className="size-5"
            checked={employee.any_outlet}
            disabled={anywhere.busy}
            onChange={(event) => {
              const allowed = event.target.checked;
              void anywhere.run(() => change(`${base}/any-outlet`, { allowed }), "Saved.");
            }}
          />
          Can check in and out at any outlet
        </label>
        <p className="text-sm">
          When this is off, they can only use their own outlet, or the one they are covering. Their
          shift and leave always follow that outlet.
        </p>
        <Notice error={anywhere.error} done={anywhere.done} />
      </div>
      <Actions
        choices={[
          {
            label: "Transfer to another outlet",
            icon: "swap",
            form: (
              <form
                className="space-y-3"
                onSubmit={transfer.submit(
                  () => change(`${base}/transfer`, { outlet_id: Number(to), start_date: from }),
                  "Transfer saved.",
                )}
              >
                <Select label="New home outlet" required value={to} onChange={(e) => setTo(e.target.value)}>
                  <OutletOptions outlets={outlets} />
                </Select>
                <Field
                  label="From date"
                  type="date"
                  required
                  min={employee.today}
                  value={from}
                  onChange={(e) => setFrom(e.target.value)}
                />
                <p className="text-sm">This replaces any transfer planned from that date on.</p>
                <Notice error={transfer.error} done={transfer.done} />
                <Button type="submit" disabled={transfer.busy}>
                  Transfer
                </Button>
              </form>
            ),
          },
          {
            label: "Add temporary cover",
            icon: "calendar",
            form: (
              <form
                className="space-y-3"
                onSubmit={cover.submit(
                  () =>
                    change(`${base}/temporary-assignments`, {
                      outlet_id: Number(at),
                      start_date: start,
                      end_date: end,
                    }),
                  "Cover saved.",
                )}
              >
                <Select label="Cover at" required value={at} onChange={(e) => setAt(e.target.value)}>
                  <OutletOptions outlets={outlets} />
                </Select>
                <Field
                  label="First day"
                  type="date"
                  required
                  min={employee.today}
                  value={start}
                  onChange={(e) => setStart(e.target.value)}
                />
                <Field
                  label="Last day"
                  type="date"
                  required
                  min={start}
                  value={end}
                  onChange={(e) => setEnd(e.target.value)}
                />
                <Notice error={cover.error} done={cover.done} />
                <Button type="submit" disabled={cover.busy}>
                  Add cover
                </Button>
              </form>
            ),
          },
        ]}
      />
    </Section>
  );
}

function ShiftSection({ employee, shifts, change }: Props) {
  const action = useAction();
  const [shift, setShift] = useState("");
  const [from, setFrom] = useState(employee.today);

  return (
    <Section title="Shift">
      {employee.shift_overrides.length === 0 ? (
        <p>No shift of their own. The outlet's shift, or the default, applies.</p>
      ) : (
        <ul>
          {employee.shift_overrides.map((row) => (
            <li key={row.start_date}>
              <span className="font-semibold">{row.name}</span>, from {row.start_date}
              {row.end_date ? ` to ${row.end_date}` : ""}
            </li>
          ))}
        </ul>
      )}
      <Notice error={action.error} done={action.done} />
      <Actions
        choices={[
          {
            label: "Change shift",
            icon: "clock",
            form: (
              <form
                className="space-y-3"
                onSubmit={action.submit(
                  () =>
                    change(`/admin/employees/${employee.id}/shift-policy`, {
                      shift_policy_id: shift ? Number(shift) : null,
                      start_date: from,
                    }),
                  "Shift saved.",
                )}
              >
                <Select label="Shift" value={shift} onChange={(e) => setShift(e.target.value)}>
                  <ShiftOptions shifts={shifts} blank="Use the outlet's or default shift" />
                </Select>
                <Field
                  label="From date"
                  type="date"
                  required
                  min={employee.today}
                  value={from}
                  onChange={(e) => setFrom(e.target.value)}
                />
                <Button type="submit" disabled={action.busy}>
                  Save shift
                </Button>
              </form>
            ),
          },
        ]}
      />
    </Section>
  );
}

function SalarySection({ employee, change }: Props) {
  const action = useAction();
  const [amount, setAmount] = useState("");
  const [from, setFrom] = useState(employee.today);
  const [reason, setReason] = useState("");

  return (
    <Section title="Salary">
      <ul>
        {employee.salaries.map((row) => (
          <li key={row.effective_from}>
            <span className="font-semibold">₹{row.monthly_amount.toLocaleString("en-IN")}</span> from{" "}
            {row.effective_from}: {row.reason}
          </li>
        ))}
      </ul>
      <Notice error={action.error} done={action.done} />
      <Actions
        choices={[
          {
            label: "Change salary",
            icon: "wallet",
            form: (
              <form
                className="space-y-3"
                onSubmit={action.submit(
                  () =>
                    change(`/admin/employees/${employee.id}/salary`, {
                      monthly_amount: amount,
                      effective_from: from,
                      reason,
                    }),
                  "Salary saved.",
                )}
              >
                <Field
                  label="Monthly salary in rupees"
                  type="number"
                  min={0}
                  step="0.01"
                  required
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                />
                <Field
                  label="From date"
                  type="date"
                  required
                  min={employee.today}
                  value={from}
                  onChange={(e) => setFrom(e.target.value)}
                />
                <Field
                  label="Reason"
                  required
                  maxLength={500}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                />
                <Button type="submit" disabled={action.busy}>
                  Save salary
                </Button>
              </form>
            ),
          },
        ]}
      />
    </Section>
  );
}

function AccountSection({ employee, change }: Props) {
  const details = useAction();
  const password = useAction();
  const [name, setName] = useState(employee.full_name);
  const [phone, setPhone] = useState(employee.phone);
  const [temporary, setTemporary] = useState("");
  const base = `/admin/employees/${employee.id}`;

  return (
    <Section title="Account">
      <Actions
        choices={[
          {
            label: "Edit name or phone",
            icon: "fix",
            form: (
              <form
                className="space-y-3"
                onSubmit={details.submit(
                  () => change(base, { full_name: name, phone }, "PATCH"),
                  "Details saved.",
                )}
              >
                <Field label="Full name" required value={name} onChange={(e) => setName(e.target.value)} />
                <Field
                  label="Phone number"
                  type="tel"
                  required
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
                <Notice error={details.error} done={details.done} />
                <Button type="submit" disabled={details.busy}>
                  Save details
                </Button>
              </form>
            ),
          },
          {
            label: "Reset password",
            icon: "key",
            form: (
              <form
                className="space-y-3"
                onSubmit={password.submit(async () => {
                  await change(`${base}/reset-password`, { temporary_password: temporary });
                  setTemporary("");
                }, "Password reset. Tell the employee the temporary password.")}
              >
                <Field
                  label="Temporary password"
                  autoComplete="off"
                  required
                  minLength={8}
                  maxLength={128}
                  hint={`${PASSWORD_HINT} They must change it at next sign-in.`}
                  value={temporary}
                  onChange={(e) => setTemporary(e.target.value)}
                />
                <Notice error={password.error} done={password.done} />
                <Button type="submit" disabled={password.busy}>
                  Reset password
                </Button>
              </form>
            ),
          },
        ]}
      />
    </Section>
  );
}

function StatusSection({ employee, change }: Props) {
  const action = useAction();
  const [confirming, setConfirming] = useState(false);
  const [lastDay, setLastDay] = useState(employee.today);
  const joined = employee.joining_date ?? employee.today;

  const set = (next: "suspend" | "reactivate" | "deactivate") =>
    void action.run(async () => {
      await change(`/admin/employees/${employee.id}/status`, {
        action: next,
        ...(next === "deactivate" && { last_working_day: lastDay }),
      });
      setConfirming(false);
    });

  return (
    <Section title="Access">
      <Notice error={action.error} />
      {employee.status === "deactivated" && (
        <p>
          Reactivate only to undo a mistake. Someone who left and is coming back should register
          again.
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        {employee.status === "active" && (
          <Button variant="plain" disabled={action.busy} onClick={() => set("suspend")}>
            Suspend
          </Button>
        )}
        {employee.status !== "active" && (
          <Button variant="plain" disabled={action.busy} onClick={() => set("reactivate")}>
            Reactivate
          </Button>
        )}
        {employee.status !== "deactivated" && !confirming && (
          <Button variant="danger" onClick={() => setConfirming(true)}>
            Deactivate
          </Button>
        )}
      </div>
      {confirming && employee.status !== "deactivated" && (
        <div className="space-y-3 rounded-md border border-bad p-3">
          <p>
            Deactivate {employee.full_name}? Salary is paid up to their last working day. Their
            history is kept.
          </p>
          <Field
            label="Last working day"
            type="date"
            required
            min={joined}
            max={joined > employee.today ? joined : employee.today}
            value={lastDay}
            onChange={(e) => setLastDay(e.target.value)}
          />
          <div className="flex gap-3">
            <Button variant="danger" disabled={action.busy} onClick={() => set("deactivate")}>
              Yes, deactivate
            </Button>
            <Button variant="plain" onClick={() => setConfirming(false)}>
              Keep account
            </Button>
          </div>
        </div>
      )}
    </Section>
  );
}

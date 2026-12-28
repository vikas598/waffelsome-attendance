import { useAuth } from "../components/auth";
import { useAction } from "../components/hooks";
import { Shell } from "../components/Shell";
import { Button, CARD, Notice, PageTitle, StatusText } from "../components/ui";
import EmployeeShell from "./EmployeeShell";
import TodayPanel from "./TodayPanel";

const EXPLANATION = {
  pending: "An admin will check your phone number and approve your account.",
  rejected: "Your registration was not approved. Speak to your admin, or register again.",
  suspended: "You cannot use attendance while suspended. Speak to your admin.",
  deactivated: "This account is closed. Speak to your admin.",
};

export default function HomePage() {
  const { me, reload } = useAuth();
  const { busy, error, run } = useAction();
  if (!me) return null;

  if (me.status === "active") {
    return (
      <EmployeeShell>
        <PageTitle>{me.full_name}</PageTitle>
        <TodayPanel />
        <p className="text-sm text-muted">
          Employee code {me.employee_code}, phone {me.phone}
        </p>
      </EmployeeShell>
    );
  }

  return (
    <Shell>
      <PageTitle>{me.full_name}</PageTitle>
      <dl className={`${CARD} grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-2`}>
        <dt>Account</dt>
        <dd>
          <StatusText status={me.status} />
        </dd>
        <dt>Phone</dt>
        <dd>{me.phone}</dd>
      </dl>
      <p>{EXPLANATION[me.status]}</p>
      <Notice error={error} />
      {me.status === "pending" && (
        <Button variant="plain" disabled={busy} onClick={() => void run(reload)}>
          Check again
        </Button>
      )}
    </Shell>
  );
}

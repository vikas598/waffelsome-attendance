import { Link } from "react-router-dom";

import { useAuth } from "../components/auth";
import { useAction } from "../components/hooks";
import { Shell } from "../components/Shell";
import { Button, Notice, PageTitle, StatusText } from "../components/ui";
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
      <Shell>
        <PageTitle
          action={
            <Link to="/history" className="underline">
              My attendance
            </Link>
          }
        >
          {me.full_name}
        </PageTitle>
        <TodayPanel />
        <p className="text-sm opacity-80">
          Employee code {me.employee_code}, phone {me.phone}
        </p>
      </Shell>
    );
  }

  return (
    <Shell>
      <PageTitle>{me.full_name}</PageTitle>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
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

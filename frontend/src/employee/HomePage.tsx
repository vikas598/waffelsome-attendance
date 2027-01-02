import { Navigate } from "react-router-dom";

import { useAuth } from "../components/auth";
import { useAction } from "../components/hooks";
import Loader from "../components/Loader";
import { Shell } from "../components/Shell";
import {
  Avatar,
  Button,
  CARD,
  COLUMN,
  Notice,
  PageTitle,
  StatusText,
} from "../components/ui";
import EmployeeShell from "./EmployeeShell";
import TodayPanel from "./TodayPanel";
import { useFacePhotoNeeded } from "./useFacePhotoNeeded";

const EXPLANATION = {
  pending: "An admin will check your phone number and approve your account.",
  rejected: "Your registration was not approved. Speak to your admin, or register again.",
  suspended: "You cannot use attendance while suspended. Speak to your admin.",
  deactivated: "This account is closed. Speak to your admin.",
};

export default function HomePage() {
  const { me, reload } = useAuth();
  const { busy, error, run } = useAction();
  const askForFace = useFacePhotoNeeded(me);
  if (!me) return null;

  if (me.status === "active") {
    if (askForFace) return <Navigate to="/face-photo" replace />;
    return (
      <EmployeeShell>
        <PageTitle>{me.full_name}</PageTitle>
        <div className={`${COLUMN} max-w-3xl`}>
          {askForFace === null ? <Loader /> : <TodayPanel />}
        </div>
      </EmployeeShell>
    );
  }

  return (
    <Shell>
      <PageTitle>{me.full_name}</PageTitle>
      <section className={`${CARD} space-y-4`}>
        <div className="flex items-center gap-3">
          <Avatar name={me.full_name} src={me.photo_url} />
          <dl className="grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-1">
            <dt>Account</dt>
            <dd>
              <StatusText status={me.status} />
            </dd>
            <dt>Phone</dt>
            <dd>{me.phone}</dd>
          </dl>
        </div>
        <p className="border-t border-line pt-4">{EXPLANATION[me.status]}</p>
        <Notice error={error} />
        {me.status === "pending" && (
          <Button
            variant="plain"
            className="w-full"
            disabled={busy}
            onClick={() => void run(reload)}
          >
            Check again
          </Button>
        )}
      </section>
    </Shell>
  );
}

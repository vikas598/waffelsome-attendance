import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";

import { homeFor, useAuth } from "./auth";
import { useAction } from "./hooks";
import { PASSWORD_HINT } from "./RegisterPage";
import { Shell } from "./Shell";
import { Button, CARD, Field, Notice, PageTitle } from "./ui";

export default function ChangePasswordPage() {
  const { me, changePassword } = useAuth();
  const navigate = useNavigate();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const { busy, error, submit } = useAction();

  if (!me) return <Navigate to="/login" replace />;

  const change = async () => {
    await changePassword(current, next);
    navigate(homeFor(me), { replace: true });
  };

  return (
    <Shell>
      <PageTitle>Change password</PageTitle>
      {me.must_change_password && (
        <p>Your admin set a temporary password. Choose your own to continue.</p>
      )}
      <form className={`${CARD} space-y-4`} onSubmit={submit(change)}>
        <Field
          label={me.must_change_password ? "Temporary password" : "Current password"}
          type="password"
          autoComplete="current-password"
          required
          value={current}
          onChange={(event) => setCurrent(event.target.value)}
        />
        <Field
          label="New password"
          type="password"
          autoComplete="new-password"
          required
          minLength={8}
          maxLength={128}
          hint={PASSWORD_HINT}
          value={next}
          onChange={(event) => setNext(event.target.value)}
        />
        <Notice error={error} />
        <Button type="submit" disabled={busy} className="w-full">
          Change password
        </Button>
      </form>
      {!me.must_change_password && (
        <p>
          <Link to={homeFor(me)} className="underline">
            Back
          </Link>
        </p>
      )}
    </Shell>
  );
}

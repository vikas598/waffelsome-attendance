import { useState } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";

import { homeFor, useAuth } from "./auth";
import { useAction } from "./hooks";
import { Shell } from "./Shell";
import { Button, CARD, Field, Notice, PageTitle } from "./ui";

export default function LoginPage() {
  const { me, signIn } = useAuth();
  const registered = (useLocation().state as { registered?: string } | null)?.registered;
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, submit } = useAction();

  if (me) return <Navigate to={homeFor(me)} replace />;

  return (
    <Shell>
      <PageTitle>Sign in</PageTitle>
      <Notice done={error ? undefined : registered} />
      <form className={`${CARD} space-y-4`} onSubmit={submit(() => signIn(phone, password))}>
        <Field
          label="Phone number"
          type="tel"
          autoComplete="username"
          required
          value={phone}
          onChange={(event) => setPhone(event.target.value)}
        />
        <Field
          label="Password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <Notice error={error} />
        <Button type="submit" disabled={busy} className="w-full">
          Sign in
        </Button>
      </form>
      <p>
        New here?{" "}
        <Link to="/register" className="font-semibold underline">
          Create an account
        </Link>
      </p>
      <p className="text-sm text-muted">Forgot your password? Ask your admin to reset it.</p>
    </Shell>
  );
}

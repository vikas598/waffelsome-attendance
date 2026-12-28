import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";

import { api } from "../api/client";
import { homeFor, useAuth } from "./auth";
import { useAction } from "./hooks";
import { Shell } from "./Shell";
import { Button, CARD, Field, Notice, PageTitle } from "./ui";

export const PASSWORD_HINT = "At least 8 characters, with a letter and a number.";

export default function RegisterPage() {
  const { me } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, submit } = useAction();

  if (me) return <Navigate to={homeFor(me)} replace />;

  const register = async () => {
    const result = await api<{ message: string }>("/auth/register", {
      method: "POST",
      body: { full_name: fullName, phone, password },
    });
    navigate("/login", { state: { registered: result.message } });
  };

  return (
    <Shell>
      <PageTitle>Create an account</PageTitle>
      <form className={`${CARD} space-y-4`} onSubmit={submit(register)}>
        <Field
          label="Full name"
          autoComplete="name"
          required
          maxLength={120}
          value={fullName}
          onChange={(event) => setFullName(event.target.value)}
        />
        <Field
          label="Phone number"
          type="tel"
          autoComplete="username"
          required
          hint="Your 10-digit Indian mobile number."
          value={phone}
          onChange={(event) => setPhone(event.target.value)}
        />
        <Field
          label="Password"
          type="password"
          autoComplete="new-password"
          required
          minLength={8}
          maxLength={128}
          hint={PASSWORD_HINT}
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <Notice error={error} />
        <Button type="submit" disabled={busy} className="w-full">
          Create account
        </Button>
      </form>
      <p>
        Already registered?{" "}
        <Link to="/login" className="font-semibold underline">
          Sign in
        </Link>
      </p>
    </Shell>
  );
}

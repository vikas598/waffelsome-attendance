import { useState } from "react";

import { api } from "../api/client";
import type { Admin } from "../api/types";
import { useAction, useLoad } from "../components/hooks";
import { PASSWORD_HINT } from "../components/RegisterPage";
import {
  Button,
  CARD,
  COLUMN,
  Field,
  Avatar,
  LIST,
  Notice,
  PageTitle,
  ROW,
  SPLIT,
} from "../components/ui";
import Loader from "../components/Loader";

const EMPTY = { full_name: "", phone: "", password: "" };

export default function AdminsPage() {
  const { data: admins, error, reload } = useLoad<Admin[]>("/admin/admins");
  const action = useAction();
  const [form, setForm] = useState(EMPTY);
  const change = (field: keyof typeof form) => (event: { target: { value: string } }) =>
    setForm({ ...form, [field]: event.target.value });

  const add = async () => {
    await api("/admin/admins", { method: "POST", body: form });
    setForm(EMPTY);
    await reload();
  };

  return (
    <>
      <PageTitle>Admins</PageTitle>
      <Notice error={error} />
      <div className={SPLIT}>
        <div className={COLUMN}>
          {!admins && !error && <Loader />}
          <ul className={LIST}>
            {admins?.map((admin) => (
              <li key={admin.id} className={`${ROW} flex items-center gap-3`}>
                <Avatar name={admin.full_name} src={admin.photo_url} />
                <p className="min-w-0">
                  <span className="font-semibold">{admin.full_name}</span>, {admin.phone}
                </p>
              </li>
            ))}
          </ul>
        </div>
        <form className={`${CARD} space-y-4`} onSubmit={action.submit(add, "Admin added.")}>
          <h2 className="text-lg font-bold">Add admin</h2>
          <p>Admins can do everything, including managing salaries and other admins.</p>
          <Field label="Full name" required value={form.full_name} onChange={change("full_name")} />
          <Field label="Phone number" type="tel" required value={form.phone} onChange={change("phone")} />
          <Field
            label="Temporary password"
            autoComplete="off"
            required
            minLength={8}
            maxLength={128}
            hint={`${PASSWORD_HINT} They must change it at first sign-in.`}
            value={form.password}
            onChange={change("password")}
          />
          <Notice error={action.error} done={action.done} />
          <Button type="submit" disabled={action.busy}>
            Add admin
          </Button>
        </form>
      </div>
    </>
  );
}

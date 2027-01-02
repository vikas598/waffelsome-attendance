import { useEffect } from "react";
import { Link } from "react-router-dom";

import { api } from "../api/client";
import type { Profile } from "../api/types";
import { useAuth } from "./auth";
import { useAction, useLoad } from "./hooks";
import Loader from "./Loader";
import PhotoInput from "./PhotoInput";
import { Button, buttonClass, CARD, Notice, PageTitle } from "./ui";

const day = (value: string) =>
  new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

/** A person's own details and photo, for staff and admins alike. */
export default function ProfilePage() {
  const { me, reload, renewPhoto, signOut } = useAuth();
  const { data: profile, error } = useLoad<Profile>("/me/profile");
  const action = useAction();
  const { run } = action;

  // A photo link lasts an hour, so ask for a fresh one on opening the page.
  useEffect(() => {
    void run(reload);
    // Once, on opening: `run` is a new function on every draw.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!me) return null;

  const save = (photo: Blob) =>
    void run(async () => {
      const form = new FormData();
      form.set("photo", photo, "profile.jpg");
      await api("/me/photo", { method: "PUT", body: form });
      await reload();
    }, "Photo saved.");

  const details: [string, string | null | undefined][] = [
    ["Phone", me.phone],
    ...(me.role === "admin"
      ? ([["Role", "Admin"]] as [string, string][])
      : ([
          ["Employee code", me.employee_code],
          ["Outlet", profile?.outlet_name],
          ["Shift", profile?.shift_name],
          ["Joined", profile?.joining_date && day(profile.joining_date)],
        ] as [string, string | null | undefined][])),
  ];

  return (
    <>
      <PageTitle>Profile</PageTitle>
      <Notice error={error} />
      <section className={`${CARD} max-w-xl space-y-4`}>
        <h2 className="text-xl font-bold break-words">{me.full_name}</h2>
        <PhotoInput
          name={me.full_name}
          src={me.photo_url}
          disabled={action.busy}
          onPick={save}
          onFail={renewPhoto}
        />
        <Notice error={action.error} done={action.done} />
        {!profile && !error ? (
          <Loader />
        ) : (
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 border-t border-line pt-4">
            {details.map(([label, value]) => (
              <div key={label} className="contents">
                <dt className="text-muted">{label}</dt>
                <dd className="break-words">{value || "Not set"}</dd>
              </div>
            ))}
          </dl>
        )}
        <div className="flex flex-wrap gap-3 border-t border-line pt-4">
          {me.role === "employee" && (
            <Link to="/face-photo" className={`${buttonClass("plain")} flex items-center`}>
              Face photo
            </Link>
          )}
          <Link to="/change-password" className={`${buttonClass("plain")} flex items-center`}>
            Password
          </Link>
          <Button variant="plain" onClick={() => void signOut()}>
            Sign out
          </Button>
        </div>
      </section>
    </>
  );
}

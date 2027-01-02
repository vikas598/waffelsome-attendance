import { useEffect, useState } from "react";

import { api } from "../api/client";
import type { Settings } from "../api/types";
import { useAction, useLoad } from "../components/hooks";
import { Button, CARD, Field, Notice, PageTitle } from "../components/ui";
import Loader from "../components/Loader";

type Key = keyof Settings;

const RULES: { key: Key; label: string; min: number; max: number; hint: string }[] = [
  {
    key: "checkout_cutoff_hours",
    label: "Hours before a missed checkout",
    min: 1,
    max: 23,
    hint: "A session still open after this long is marked incomplete.",
  },
  {
    key: "paid_leaves_per_month",
    label: "Paid leave days a month",
    min: 0,
    max: 31,
    hint: "Applies from this month on. Earlier months keep the limit they had.",
  },
  {
    key: "max_leaves_per_outlet",
    label: "People on leave at one outlet a day",
    min: 0,
    max: 100,
    hint: "Approving more needs a reason.",
  },
  {
    key: "payroll_divisor",
    label: "Salary divisor",
    min: 1,
    max: 31,
    hint: "Changes every month that is not finalized. Finalize past months first.",
  },
  {
    key: "media_retention_days",
    label: "Days to keep photos and locations",
    min: 1,
    max: 3650,
    hint: "Older ones are deleted and cannot be recovered.",
  },
  {
    key: "face_match_pct",
    label: "How alike faces must be, in %",
    min: 50,
    max: 100,
    hint: "Higher catches more wrong people, but refuses more of the right ones.",
  },
];

export default function RulesPage() {
  const { data, error, setData } = useLoad<Settings>("/admin/settings");
  const action = useAction();
  const [form, setForm] = useState<Record<string, string>>({});

  useEffect(() => {
    if (data) setForm(Object.fromEntries(RULES.map(({ key }) => [key, String(data[key])])));
  }, [data]);

  const changes = data
    ? Object.fromEntries(
        RULES.filter(({ key }) => form[key] && Number(form[key]) !== data[key]).map(({ key }) => [
          key,
          Number(form[key]),
        ]),
      )
    : {};
  const deletesMore = data && changes.media_retention_days < data.media_retention_days;

  const save = async () => {
    setData(await api<Settings>("/admin/settings", { method: "PATCH", body: changes }));
  };

  return (
    <>
      <PageTitle>Rules</PageTitle>
      <Notice error={error} />
      {!data && !error && <Loader />}
      {data && (
        <form className={`${CARD} max-w-xl space-y-4`} onSubmit={action.submit(save, "Saved.")}>
          {RULES.map(({ key, label, min, max, hint }) => (
            <Field
              key={key}
              label={label}
              hint={hint}
              type="number"
              inputMode="numeric"
              min={min}
              max={max}
              required
              value={form[key] ?? ""}
              onChange={(event) => setForm({ ...form, [key]: event.target.value })}
            />
          ))}
          {deletesMore && (
            <p role="alert" className="rounded-md border-l-4 border-bad bg-red-50 px-3 py-2 text-bad">
              Saving this deletes photos and locations older than {changes.media_retention_days}{" "}
              days at the next scheduled run. They cannot be recovered.
            </p>
          )}
          <Notice error={action.error} done={action.done} />
          <Button type="submit" disabled={action.busy || Object.keys(changes).length === 0}>
            Save rules
          </Button>
        </form>
      )}
    </>
  );
}

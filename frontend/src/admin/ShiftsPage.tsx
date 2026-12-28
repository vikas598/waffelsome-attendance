import { useState } from "react";

import { api } from "../api/client";
import type { ShiftPolicy } from "../api/types";
import { useAction, useLoad } from "../components/hooks";
import {
  Badge,
  Button,
  CARD,
  COLUMN,
  Field,
  LIST,
  Notice,
  PageTitle,
  ROW,
  SPLIT,
} from "../components/ui";
import Loader from "../components/Loader";

export function hoursText(minutes: number): string {
  const rest = minutes % 60;
  return rest ? `${Math.floor(minutes / 60)} h ${rest} min` : `${minutes / 60} h`;
}

const EMPTY = { id: 0, name: "", hours: "", redBelow: "75" };

export default function ShiftsPage() {
  const { data: shifts, error, reload } = useLoad<ShiftPolicy[]>("/admin/shift-policies");
  const action = useAction();
  const [form, setForm] = useState(EMPTY);

  const save = async () => {
    const body = {
      name: form.name,
      required_minutes: Math.round(Number(form.hours) * 60),
      red_below_pct: Number(form.redBelow),
    };
    await api(form.id ? `/admin/shift-policies/${form.id}` : "/admin/shift-policies", {
      method: form.id ? "PATCH" : "POST",
      body,
    });
    setForm(EMPTY);
    await reload();
  };

  const makeDefault = (shift: ShiftPolicy) =>
    action.run(async () => {
      await api(`/admin/shift-policies/${shift.id}`, {
        method: "PATCH",
        body: { is_default: true },
      });
      await reload();
    });

  return (
    <>
      <PageTitle>Shifts</PageTitle>
      <div className={SPLIT}>
        <div className={COLUMN}>
          <p>
            The default shift applies when neither the employee nor the outlet has one. The first shift
            you add becomes the default.
          </p>
          <Notice error={error} />
          {!shifts && !error && <Loader />}
          <ul className={LIST}>
            {shifts?.map((shift) => (
              <li key={shift.id} className={`${ROW} flex flex-wrap items-center justify-between gap-3`}>
                <div>
                  <p className="font-semibold">
                    {shift.name}
                    {shift.is_default && (
                      <span className="ml-2">
                        <Badge tone="neutral">Default</Badge>
                      </span>
                    )}
                  </p>
                  <p className="text-sm text-muted">
                    {hoursText(shift.required_minutes)} a day. Red under {shift.red_below_pct}%.
                  </p>
                </div>
                <div className="flex gap-2">
                  {!shift.is_default && (
                    <Button variant="plain" disabled={action.busy} onClick={() => void makeDefault(shift)}>
                      Make default
                    </Button>
                  )}
                  <Button
                    variant="plain"
                    onClick={() =>
                      setForm({
                        id: shift.id,
                        name: shift.name,
                        hours: String(shift.required_minutes / 60),
                        redBelow: String(shift.red_below_pct),
                      })
                    }
                  >
                    Edit
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <form className={`${CARD} space-y-4`} onSubmit={action.submit(save, "Shift saved.")}>
          <h2 className="text-lg font-bold">{form.id ? "Edit shift" : "Add shift"}</h2>
          <Field
            label="Name"
            required
            maxLength={80}
            value={form.name}
            onChange={(event) => setForm({ ...form, name: event.target.value })}
          />
          <Field
            label="Required hours a day"
            type="number"
            step="any"
            min={1}
            max={23}
            required
            value={form.hours}
            onChange={(event) => setForm({ ...form, hours: event.target.value })}
          />
          <Field
            label="Show red below this percent of the hours"
            type="number"
            min={1}
            max={99}
            required
            value={form.redBelow}
            onChange={(event) => setForm({ ...form, redBelow: event.target.value })}
          />
          <Notice error={action.error} done={action.done} />
          <div className="flex gap-3">
            <Button type="submit" disabled={action.busy}>
              Save shift
            </Button>
            {form.id !== 0 && (
              <Button variant="plain" onClick={() => setForm(EMPTY)}>
                Cancel
              </Button>
            )}
          </div>
        </form>
      </div>
    </>
  );
}

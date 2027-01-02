import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { api } from "../api/client";
import type { FaceCheckMode, FaceResults, Outlet, ShiftPolicy } from "../api/types";
import { useAction, useLoad } from "../components/hooks";
import MapPreview from "../components/MapPreview";
import { Button, CARD, Field, Notice, PageTitle, Select } from "../components/ui";
import Loader from "../components/Loader";
import { FACE_MODE, NoFaceService } from "./FaceResults";

const MODE_HINT: Record<FaceCheckMode, string> = {
  off: "Check-in photos are not compared.",
  record: "Photos are compared and you see the results. Staff notice nothing.",
  on: "If the face does not match, staff get two more tries. Then they are checked in and you get an alert.",
};

/** Under the switch, when the server could not check a face anyway. */
function FaceServiceNote() {
  const { data } = useLoad<FaceResults>("/admin/face-photos/results");
  return data && !data.connected ? <NoFaceService /> : null;
}

export default function OutletFormPage() {
  const { outletId } = useParams();
  const shifts = useLoad<ShiftPolicy[]>("/admin/shift-policies");
  if (!outletId) return <OutletForm shifts={shifts.data ?? []} />;
  return <ExistingOutlet id={outletId} shifts={shifts.data ?? []} />;
}

function ExistingOutlet({ id, shifts }: { id: string; shifts: ShiftPolicy[] }) {
  const { data, error } = useLoad<Outlet>(`/admin/outlets/${id}`);
  if (error) return <Notice error={error} />;
  if (!data) return <Loader />;
  return <OutletForm key={data.id} outlet={data} shifts={shifts} />;
}

function OutletForm({ outlet, shifts }: { outlet?: Outlet; shifts: ShiftPolicy[] }) {
  const navigate = useNavigate();
  const { busy, error, submit } = useAction();
  const [form, setForm] = useState({
    name: outlet?.name ?? "",
    address: outlet?.address ?? "",
    latitude: outlet ? String(outlet.latitude) : "",
    longitude: outlet ? String(outlet.longitude) : "",
    radius: outlet ? String(outlet.radius_m) : "",
    shift: outlet?.shift_policy_id ? String(outlet.shift_policy_id) : "",
    active: outlet?.is_active ?? true,
    face: (outlet?.face_check ?? "off") as FaceCheckMode,
  });
  const change = (field: keyof typeof form) => (event: { target: { value: string } }) =>
    setForm({ ...form, [field]: event.target.value });

  const latitude = Number(form.latitude);
  const longitude = Number(form.longitude);
  const showMap =
    form.latitude.trim() !== "" &&
    form.longitude.trim() !== "" &&
    Math.abs(latitude) <= 90 &&
    Math.abs(longitude) <= 180;

  const save = async () => {
    const body = {
      name: form.name,
      address: form.address,
      latitude: form.latitude,
      longitude: form.longitude,
      radius_m: form.radius,
      shift_policy_id: form.shift ? Number(form.shift) : null,
      is_active: form.active,
      face_check: form.face,
    };
    await api(outlet ? `/admin/outlets/${outlet.id}` : "/admin/outlets", {
      method: outlet ? "PATCH" : "POST",
      body,
    });
    navigate("/admin/outlets");
  };

  return (
    <>
      <PageTitle>{outlet ? outlet.name : "Add outlet"}</PageTitle>
      <form className={`${CARD} max-w-xl space-y-4`} onSubmit={submit(save)}>
        <Field label="Name" required maxLength={120} value={form.name} onChange={change("name")} />
        <Field
          label="Address"
          required
          maxLength={500}
          value={form.address}
          onChange={change("address")}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <Field
            label="Latitude"
            type="number"
            step="any"
            min={-90}
            max={90}
            required
            value={form.latitude}
            onChange={change("latitude")}
          />
          <Field
            label="Longitude"
            type="number"
            step="any"
            min={-180}
            max={180}
            required
            value={form.longitude}
            onChange={change("longitude")}
          />
        </div>
        <Field
          label="Check-in radius in metres"
          type="number"
          min={1}
          max={100000}
          step={1}
          required
          value={form.radius}
          onChange={change("radius")}
        />
        {form.radius !== "" && Number(form.radius) < 50 && (
          <p className="rounded-md bg-tint p-3">
            A phone's location can be up to 50 m off, mostly indoors. With a smaller radius, people
            who are at the outlet may be refused.
          </p>
        )}
        {showMap ? (
          <MapPreview latitude={latitude} longitude={longitude} radius={Number(form.radius)} />
        ) : (
          <p className="text-sm text-muted">Enter the coordinates to check the point on a map.</p>
        )}
        <Select label="Shift at this outlet" value={form.shift} onChange={change("shift")}>
          <option value="">Use the default shift</option>
          {shifts.map((shift) => (
            <option key={shift.id} value={shift.id}>
              {shift.name}
            </option>
          ))}
        </Select>
        <div className="space-y-2">
          <Select label="Face check at check-in" value={form.face} onChange={change("face")}>
            {Object.entries(FACE_MODE).map(([mode, label]) => (
              <option key={mode} value={mode}>
                {label}
              </option>
            ))}
          </Select>
          <p className="text-sm text-muted">{MODE_HINT[form.face]}</p>
          {form.face !== "off" && <FaceServiceNote />}
        </div>
        <label className="flex min-h-11 items-center gap-3 font-medium">
          <input
            type="checkbox"
            className="size-5"
            checked={form.active}
            onChange={(event) => setForm({ ...form, active: event.target.checked })}
          />
          Active
        </label>
        {outlet && !form.active && outlet.employee_count > 0 && (
          <p className="rounded-md bg-tint p-3">
            Employees assigned to this outlet: {outlet.employee_count}. Transfer them if they
            should work elsewhere.
          </p>
        )}
        <Notice error={error} />
        <div className="flex gap-3">
          <Button type="submit" disabled={busy}>
            Save outlet
          </Button>
          <Button variant="plain" onClick={() => navigate("/admin/outlets")}>
            Cancel
          </Button>
        </div>
      </form>
    </>
  );
}

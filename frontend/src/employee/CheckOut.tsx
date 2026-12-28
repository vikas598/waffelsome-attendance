import { useState } from "react";

import { api } from "../api/client";
import type { Today } from "../api/types";
import { useAction } from "../components/hooks";
import { Waffle } from "../components/Loader";
import { Button, Notice } from "../components/ui";
import { formatDuration, minutesBetween } from "./format";
import { readPosition } from "./location";

/** Asks first, with the hours so far, because a day has only one checkout. */
export default function CheckOut({ onDone }: { onDone: () => Promise<void> }) {
  const [worked, setWorked] = useState<number | null>(null);
  const { busy, error, run } = useAction();

  const ask = () =>
    run(async () => {
      // A fresh answer, so the hours are counted on the server's clock.
      const today = await api<Today>("/me/today");
      if (today.action !== "check_out" || !today.session) return onDone();
      setWorked(minutesBetween(today.session.check_in_at, today.server_now));
    });

  const confirm = () =>
    run(async () => {
      const position = await readPosition();
      await api("/me/attendance/check-out", { method: "POST", body: position });
      await onDone();
    });

  return (
    <div className="space-y-3">
      <Notice error={error} />
      {worked === null ? (
        <Button className="min-h-14 w-full text-base!" disabled={busy} onClick={ask}>
          Check out
        </Button>
      ) : (
        <>
          <p className="text-lg">
            You have worked <strong>{formatDuration(worked)}</strong>. You can check out only once.
          </p>
          <div className="flex gap-3">
            <Button className="flex-1" disabled={busy} onClick={confirm}>
              {busy && <Waffle className="mr-2 inline-block size-6 bg-white align-middle" />}
              {busy ? "Checking out…" : "Check out now"}
            </Button>
            <Button variant="plain" disabled={busy} onClick={() => setWorked(null)}>
              Keep working
            </Button>
          </div>
        </>
      )}
    </div>
  );
}

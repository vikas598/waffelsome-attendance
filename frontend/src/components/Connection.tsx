import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import Icon from "./icons";
import { Button } from "./ui";

type Retry = () => Promise<void>;

// What could not be loaded. However many parts of a screen fail, they share one box.
const failed = new Set<Retry>();
const listeners = new Set<() => void>();
const changed = () => listeners.forEach((listener) => listener());

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Shows the box. Its button calls `retry`, which takes itself off once it works. */
export function connectionLost(retry: Retry): void {
  failed.add(retry);
  changed();
}

export function connectionBack(retry: Retry): void {
  if (failed.delete(retry)) changed();
}

/** The box itself: what went wrong and a button to try again. */
export function ConnectionBox({ onRetry, fault = false, busy = false }: {
  onRetry: () => void;
  /** The server did answer, but with a fault of its own. */
  fault?: boolean;
  busy?: boolean;
}) {
  return (
    <div role="alert" className="flex flex-col items-center gap-4 p-6 text-center">
      <span className="flex size-16 items-center justify-center rounded-full bg-tint text-brand">
        <Icon name="offline" className="size-8" />
      </span>
      <div className="space-y-2">
        <h2 className="text-2xl font-bold">{fault ? "Something went wrong" : "No connection"}</h2>
        <p className="text-muted">
          {fault
            ? "Wafflesome has a problem right now. Wait a moment, then try again."
            : "We can't reach Wafflesome. Check your Wi-Fi or mobile data, then try again."}
        </p>
      </div>
      <Button className="w-full" disabled={busy} onClick={onRetry}>
        {busy ? "Trying…" : "Try again"}
      </Button>
    </div>
  );
}

export const CONNECTION_CARD = "w-[calc(100%-2rem)] max-w-sm rounded-xl bg-white text-ink shadow-xl";

/** The box over a screen that could not load. Back or Escape closes it. */
export function ConnectionDialog() {
  const open = useSyncExternalStore(subscribe, () => failed.size > 0);
  const [busy, setBusy] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (open) dialog.current?.showModal();
    else dialog.current?.close();
  }, [open]);

  const retry = async () => {
    setBusy(true);
    await Promise.all([...failed].map((load) => load()));
    setBusy(false);
  };

  return (
    <dialog
      ref={dialog}
      aria-label="No connection"
      className={`${CONNECTION_CARD} m-auto backdrop:bg-ink/50`}
      onClose={() => {
        failed.clear();
        changed();
      }}
    >
      {open && <ConnectionBox busy={busy} onRetry={() => void retry()} />}
    </dialog>
  );
}

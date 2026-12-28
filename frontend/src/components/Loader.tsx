import { useEffect, useSyncExternalStore } from "react";

/** The round waffle mark, turning unevenly. The turn itself is in index.css. */
export function Waffle({ className }: { className: string }) {
  return (
    <span aria-hidden="true" className={`waffle-turn relative shrink-0 overflow-hidden rounded-full ${className}`}>
      {/* The mark sits off centre in its file. These cut it to its own circle, so it turns true. */}
      <img
        src="/circle-log.png"
        alt=""
        className="absolute max-w-none"
        style={{ width: "120.7%", left: "-14.7%", top: "-2.9%" }}
      />
    </span>
  );
}

// How many parts of the screen are waiting. However many there are, they share one waffle.
let waiting = 0;
const listeners = new Set<() => void>();

function count(change: number) {
  waiting += change;
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Put where something is still loading. It draws nothing itself: PageWaffle does. */
export default function Loader() {
  useEffect(() => {
    count(1);
    return () => count(-1);
  }, []);
  return null;
}

/**
 * The one loading waffle, in the middle of the screen. It waits a moment before showing, so
 * that a quick load does not flash. The words are only for screen readers.
 */
export function PageWaffle() {
  const loading = useSyncExternalStore(subscribe, () => waiting > 0);
  return (
    <div role="status" className="pointer-events-none fixed inset-0 z-50 flex items-center justify-center">
      {loading && (
        <>
          <span className="rounded-full bg-white p-2 shadow-lg transition-opacity delay-150 starting:opacity-0">
            <Waffle className="block size-16" />
          </span>
          <span className="sr-only">Loading…</span>
        </>
      )}
    </div>
  );
}

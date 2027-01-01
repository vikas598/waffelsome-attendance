export type Position = {
  latitude: number;
  longitude: number;
  accuracy: number;
  /** A fake GPS app made it. Only the Android app can tell. */
  mocked: boolean;
};

/** The server refuses anything rougher. Checking here too saves taking a photo for nothing. */
export const MAX_ACCURACY_M = 50;
/** Good enough to stop at once. The first readings often come from Wi-Fi and can be far off. */
const GOOD_ACCURACY_M = 10;
/** How long to wait for a better reading after the first one the server would accept. */
const SETTLE_MS = 10_000;
/** GPS can need over 30 seconds to start, and the permission question uses this time too. */
const WAIT_MS = 45_000;

type Source = (onReading: (reading: Position) => void, onProblem: (message: string) => void) => () => void;

const DENIED = "Allow location access, then try again.";
/** The plugin's failure codes. */
const APP_PROBLEMS: Record<string, string> = {
  DENIED,
  APPROXIMATE:
    "Your phone is sharing only an approximate location. In your phone's settings, open Apps, " +
    "Wafflesome, Permissions, Location, turn on “Use precise location”, then try again.",
};

/** The browser's own readings. A website cannot tell whether they are fake. */
const fromBrowser: Source = (onReading, onProblem) => {
  if (!("geolocation" in navigator)) {
    onProblem("Your location cannot be read on this device.");
    return () => {};
  }
  const watch = navigator.geolocation.watchPosition(
    ({ coords }) =>
      onReading({
        latitude: coords.latitude,
        longitude: coords.longitude,
        accuracy: coords.accuracy,
        mocked: false,
      }),
    (failure) => {
      // Other failures can pass; a refusal will not.
      if (failure.code === failure.PERMISSION_DENIED) onProblem(DENIED);
    },
    { enableHighAccuracy: true, maximumAge: 0 },
  );
  return () => navigator.geolocation.clearWatch(watch);
};

/** Android's readings, which say when a fake GPS app made them. */
const fromApp: Source = (onReading, onProblem) => {
  const stop = import("../native").then(({ watchLocation }) =>
    watchLocation(onReading, (code) =>
      onProblem(APP_PROBLEMS[code] ?? "Turn on your phone's location, then try again."),
    ),
  );
  return () => void stop.then((end) => end());
};

/**
 * The best reading the phone gives. It stops at a good one, 10 seconds after the first acceptable
 * one, or after 45 seconds.
 */
function bestPosition(): Promise<Position> {
  return new Promise((resolve, reject) => {
    let best: Position | null = null;
    let mocked = false;
    let finished = false;
    let settle: number | undefined;
    let stop = () => {};

    const finish = (problem?: string) => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      clearTimeout(settle);
      stop();
      // One fake reading spoils them all. The server refuses it and tells the admins.
      if (best && !problem) resolve({ ...best, mocked });
      else reject(new Error(problem ?? "Your location could not be read. Turn on GPS and try again."));
    };
    const timer = setTimeout(() => finish(), WAIT_MS);
    stop = (import.meta.env.MODE === "app" ? fromApp : fromBrowser)((reading) => {
      if (finished) return;
      mocked ||= reading.mocked;
      if (!best || reading.accuracy < best.accuracy) best = reading;
      if (best.accuracy <= GOOD_ACCURACY_M) finish();
      else if (best.accuracy <= MAX_ACCURACY_M) {
        settle ??= window.setTimeout(() => finish(), SETTLE_MS);
      }
    }, finish);
    // A source can fail before it has returned its stop.
    if (finished) stop();
  });
}

export async function readPosition(): Promise<Position> {
  const position = await bestPosition();
  if (position.accuracy > MAX_ACCURACY_M) {
    throw new Error(
      `Your location is only accurate to ${Math.round(position.accuracy)} m. It must be within ` +
        `${MAX_ACCURACY_M} m. Turn on Wi-Fi, move near a window or outside, then try again.`,
    );
  }
  return position;
}

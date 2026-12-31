export type Position = { latitude: number; longitude: number; accuracy: number };

/** The server refuses anything rougher. Checking here too saves taking a photo for nothing. */
export const MAX_ACCURACY_M = 50;
/** Good enough to stop at once. The first readings often come from Wi-Fi and can be far off. */
const GOOD_ACCURACY_M = 10;
/** How long to wait for a better reading after the first one the server would accept. */
const SETTLE_MS = 10_000;
/** A phone can need 10 seconds for its first reading, and the permission question uses this too. */
const WAIT_MS = 25_000;

/**
 * The best reading the phone gives. It stops at a good one, 10 seconds after the first acceptable
 * one, or after 25 seconds.
 */
function bestPosition(): Promise<Position> {
  return new Promise((resolve, reject) => {
    if (!("geolocation" in navigator)) {
      reject(new Error("Your location cannot be read on this device."));
      return;
    }
    let best: Position | null = null;
    let finished = false;
    let settle: number | undefined;

    const finish = (problem?: string) => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      clearTimeout(settle);
      navigator.geolocation.clearWatch(watch);
      if (best && !problem) resolve(best);
      else reject(new Error(problem ?? "Your location could not be read. Turn on GPS and try again."));
    };
    const timer = setTimeout(() => finish(), WAIT_MS);
    const watch = navigator.geolocation.watchPosition(
      ({ coords }) => {
        if (!best || coords.accuracy < best.accuracy) {
          best = {
            latitude: coords.latitude,
            longitude: coords.longitude,
            accuracy: coords.accuracy,
          };
        }
        if (best.accuracy <= GOOD_ACCURACY_M) finish();
        else if (best.accuracy <= MAX_ACCURACY_M) {
          settle ??= window.setTimeout(() => finish(), SETTLE_MS);
        }
      },
      (failure) => {
        // Other failures can pass; a refusal will not.
        if (failure.code === failure.PERMISSION_DENIED) {
          finish("Allow location access, then try again.");
        }
      },
      { enableHighAccuracy: true, maximumAge: 0 },
    );
  });
}

export async function readPosition(): Promise<Position> {
  const position = await bestPosition();
  if (position.accuracy > MAX_ACCURACY_M) {
    throw new Error(
      `Your location is only accurate to ${Math.round(position.accuracy)} m. It must be within ` +
        `${MAX_ACCURACY_M} m. Wait a moment or move near a window, then try again.`,
    );
  }
  return position;
}

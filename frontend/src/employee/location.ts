export type Position = { latitude: number; longitude: number; accuracy: number };

/** The server refuses anything rougher. Checking here too saves taking a photo for nothing. */
export const MAX_ACCURACY_M = 50;
const WAIT_MS = 15_000;

/**
 * The best reading the phone gives within 15 seconds. The first one is often rough, so this
 * keeps listening and stops as soon as a reading is good enough.
 */
function bestPosition(): Promise<Position> {
  return new Promise((resolve, reject) => {
    if (!("geolocation" in navigator)) {
      reject(new Error("This browser cannot read your location."));
      return;
    }
    let best: Position | null = null;
    let finished = false;

    const finish = (problem?: string) => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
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
        if (best.accuracy <= MAX_ACCURACY_M) finish();
      },
      (failure) => {
        // Other failures can pass; a refusal will not.
        if (failure.code === failure.PERMISSION_DENIED) {
          finish("Allow location access for this site, then try again.");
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

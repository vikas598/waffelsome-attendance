import { useEffect, useState } from "react";

import { api } from "../api/client";
import type { FacePhoto, Me } from "../api/types";

/** Who has been asked since the app was opened, so that "Not now" lasts until the next time. */
let askedId: number | null = null;

/**
 * Whether to ask this person for a face photo now: they have not sent one, or an admin wants
 * another. Null until it is known. If it cannot be found out, nobody is held up.
 */
export function useFacePhotoNeeded(me: Me | null): boolean | null {
  const id = me?.status === "active" ? me.id : null;
  const [needed, setNeeded] = useState<boolean | null>(id === null || askedId === id ? false : null);

  useEffect(() => {
    if (id === null || askedId === id) return setNeeded(false);
    let gone = false;
    setNeeded(null);
    api<FacePhoto>("/me/face-photo")
      .then(({ status }) => {
        if (gone) return;
        askedId = id;
        setNeeded(status === null || status === "rejected");
      })
      .catch(() => {
        if (!gone) setNeeded(false);
      });
    return () => {
      gone = true;
    };
  }, [id]);

  return needed;
}

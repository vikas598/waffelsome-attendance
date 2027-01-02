import { useEffect, useState } from "react";

import { api } from "../api/client";
import type { FacePhoto, Me } from "../api/types";

export const FACE_PHOTO_SENT = "face-photo-sent";

/** Who is known to have sent one since the app was opened, so that each screen need not ask. */
let sentId: number | null = null;

/**
 * Whether this person must send a face photo before using the app: they have not sent one, or an
 * admin wants another. Null until it is known. If it cannot be found out, nobody is held up.
 */
export function useFacePhotoNeeded(me: Me | null): boolean | null {
  const id = me?.status === "active" ? me.id : null;
  const [needed, setNeeded] = useState<boolean | null>(id === null || sentId === id ? false : null);

  useEffect(() => {
    if (id === null || sentId === id) return setNeeded(false);
    let gone = false;
    const sent = () => {
      sentId = id;
      setNeeded(false);
    };
    window.addEventListener(FACE_PHOTO_SENT, sent);
    setNeeded(null);
    api<FacePhoto>("/me/face-photo")
      .then(({ status }) => {
        if (gone) return;
        if (status === null || status === "rejected") setNeeded(true);
        else sent();
      })
      .catch(() => {
        if (!gone) setNeeded(false);
      });
    return () => {
      gone = true;
      window.removeEventListener(FACE_PHOTO_SENT, sent);
    };
  }, [id]);

  return needed;
}

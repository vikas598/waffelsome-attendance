import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";

const LASTS_MS = 3000;

/**
 * Brings the item named after # in the address into view and marks it for a moment, once the
 * list is `ready`. True if the list does not have it.
 */
export function useSpotlight(ready: boolean): boolean {
  const { hash } = useLocation();
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    if (!ready || !hash) return setMissing(false);
    const item = document.getElementById(hash.slice(1));
    setMissing(!item);
    if (!item) return;
    item.scrollIntoView({ block: "center" });
    item.classList.add("spotlight");
    const timer = window.setTimeout(() => item.classList.remove("spotlight"), LASTS_MS);
    return () => window.clearTimeout(timer);
  }, [ready, hash]);

  return missing;
}

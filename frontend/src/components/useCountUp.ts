import { useEffect, useRef, useState } from "react";

const MS = 600;

/** A number that runs up to its new value. It starts out true, in case no frame is ever drawn. */
export function useCountUp(value: number): number {
  const [shown, setShown] = useState(value);
  const last = useRef(0);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      last.current = value;
      setShown(value);
      return;
    }
    const from = last.current;
    const began = performance.now();
    let frame = 0;
    const step = (now: number) => {
      const part = Math.min(1, Math.max(0, (now - began) / MS));
      last.current = Math.round(from + (value - from) * (1 - (1 - part) ** 3));
      setShown(last.current);
      if (part < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [value]);

  return shown;
}

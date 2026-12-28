import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

/** Long enough that passing over something does not open it. */
const OPEN_MS = 120;
/** Long enough to move the pointer from the button into the card. */
const CLOSE_MS = 200;
const FOCUSABLE = "a[href], button:not(:disabled)";

/**
 * A button that shows more about what it holds. A mouse over it opens the card; a click or a tap
 * keeps it open, until Escape or a click elsewhere. On a phone the card sits at the bottom.
 */
export default function Peek({
  label,
  className = "",
  card,
  children,
}: {
  /** What the card is about, for screen readers. */
  label: string;
  className?: string;
  card: ReactNode;
  children: ReactNode;
}) {
  const [open, setOpen] = useState<"" | "hover" | "pinned">("");
  const [place, setPlace] = useState<{ top: number; left: number } | null>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const timer = useRef(0);
  const byKeyboard = useRef(false);
  const id = useId();
  const shown = open !== "";

  const later = (next: "" | "hover", wait: number) => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(
      () => setOpen((now) => (now === "pinned" ? now : next)),
      wait,
    );
  };
  const close = (refocus = false) => {
    window.clearTimeout(timer.current);
    setOpen("");
    if (refocus) trigger.current?.focus();
  };

  useEffect(() => () => window.clearTimeout(timer.current), []);

  // Under the button, or above it when there is no room below.
  useLayoutEffect(() => {
    if (!shown) {
      setPlace(null);
      return;
    }
    const position = () => {
      const at = trigger.current?.getBoundingClientRect();
      const card = box.current;
      if (!at || !card) return;
      if (at.bottom < 0 || at.top > window.innerHeight) {
        window.clearTimeout(timer.current);
        setOpen("");
        return;
      }
      const width = document.documentElement.clientWidth;
      const middle = at.left + at.width / 2 - card.offsetWidth / 2;
      const below = at.bottom + 8;
      const fits = below + card.offsetHeight <= window.innerHeight - 8;
      setPlace({
        left: Math.max(8, Math.min(middle, width - card.offsetWidth - 8)),
        top: fits ? below : Math.max(8, at.top - card.offsetHeight - 8),
      });
    };
    position();
    const resized = new ResizeObserver(position);
    if (box.current) resized.observe(box.current);
    window.addEventListener("scroll", position, true);
    window.addEventListener("resize", position);
    return () => {
      resized.disconnect();
      window.removeEventListener("scroll", position, true);
      window.removeEventListener("resize", position);
    };
  }, [shown]);

  useEffect(() => {
    if (!shown) return;
    const outside = (event: PointerEvent) => {
      const target = event.target as Node;
      if (!box.current?.contains(target) && !trigger.current?.contains(target)) close();
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") close(box.current?.contains(document.activeElement));
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [shown]);

  useEffect(() => {
    if (open === "pinned" && place && byKeyboard.current) {
      byKeyboard.current = false;
      box.current?.focus();
    }
  }, [open, place]);

  const narrow = typeof window !== "undefined" && window.innerWidth < 640;

  return (
    <>
      <button
        ref={trigger}
        type="button"
        aria-haspopup="dialog"
        aria-expanded={shown}
        aria-controls={shown ? id : undefined}
        className={`cursor-pointer text-left ${className}`}
        onPointerEnter={(event) => event.pointerType === "mouse" && later("hover", OPEN_MS)}
        onPointerLeave={(event) => event.pointerType === "mouse" && later("", CLOSE_MS)}
        onClick={(event) => {
          window.clearTimeout(timer.current);
          byKeyboard.current = event.detail === 0;
          setOpen((now) => (now === "pinned" ? "" : "pinned"));
        }}
      >
        {children}
      </button>
      {shown &&
        createPortal(
          <div
            ref={box}
            id={id}
            role="dialog"
            aria-label={label}
            tabIndex={-1}
            style={narrow ? undefined : (place ?? { top: 0, left: 0, visibility: "hidden" })}
            className="peek-in fixed z-40 max-h-[60dvh] w-72 overflow-y-auto rounded-xl border border-line bg-white p-4 text-sm shadow-xl max-sm:inset-x-2 max-sm:bottom-20 max-sm:w-auto"
            onPointerEnter={() => window.clearTimeout(timer.current)}
            onPointerLeave={(event) => event.pointerType === "mouse" && later("", CLOSE_MS)}
            onKeyDown={(event) => {
              if (event.key !== "Tab") return;
              // The card sits at the end of the page, so tabbing out returns to the button.
              const inside = [...(box.current?.querySelectorAll(FOCUSABLE) ?? [])];
              const edge = event.shiftKey ? inside[0] : inside.at(-1);
              const onCard = document.activeElement === box.current;
              if (!edge || document.activeElement === edge || (onCard && event.shiftKey)) {
                event.preventDefault();
                close(true);
              }
            }}
          >
            {card}
          </div>,
          document.body,
        )}
    </>
  );
}

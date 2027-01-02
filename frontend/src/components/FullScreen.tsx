import { useEffect, useRef, type ReactNode } from "react";

/**
 * Covers the whole screen, so that what is inside fits without scrolling. The phone's Back button
 * and Escape close it, except while it is `locked`.
 */
export default function FullScreen({ label, locked = false, onClose, children }: {
  label: string;
  locked?: boolean;
  onClose: () => void;
  children: ReactNode;
}) {
  const sheet = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (!sheet.current?.open) sheet.current?.showModal();
  }, []);

  return (
    <dialog
      ref={sheet}
      aria-label={label}
      onClose={() => (locked ? sheet.current?.showModal() : onClose())}
      className="inset-0 m-0 h-dvh max-h-none w-full max-w-none bg-cream text-ink"
    >
      <div className="mx-auto flex h-full max-w-xl flex-col gap-3 px-4 pt-[calc(1rem+var(--top-space))] pb-[calc(1rem+env(safe-area-inset-bottom))]">
        {children}
      </div>
    </dialog>
  );
}

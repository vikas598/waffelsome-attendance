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

/** Shown while something loads. The words are only for screen readers. */
export default function Loader({
  label = "Loading",
  size = "size-16",
  className = "py-8",
}: {
  label?: string;
  size?: string;
  className?: string;
}) {
  return (
    <div role="status" className={`flex justify-center ${className}`}>
      <Waffle className={`block ${size}`} />
      <span className="sr-only">{label}…</span>
    </div>
  );
}

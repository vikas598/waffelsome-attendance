import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";

import Icon from "./icons";
import { CONTROL, LABEL } from "./ui";

/** A short list that opens under its box. A phone shows a plain select as a pop-up instead. */
export default function Dropdown<Value extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: Value;
  options: { value: Value; label: string }[];
  onChange: (value: Value) => void;
}) {
  const id = useId();
  const box = useRef<HTMLDivElement>(null);
  const chosen = options.findIndex((option) => option.value === value);
  const [open, setOpen] = useState(false);
  // The option the arrow keys are on. Focus itself stays on the button.
  const [active, setActive] = useState(chosen);

  useEffect(() => {
    if (!open) return;
    const closeOutside = (event: PointerEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", closeOutside);
    return () => document.removeEventListener("pointerdown", closeOutside);
  }, [open]);

  const show = () => {
    setActive(chosen);
    setOpen(true);
  };
  const choose = (index: number) => {
    onChange(options[index].value);
    setOpen(false);
  };
  const onKeyDown = (event: KeyboardEvent) => {
    const { key } = event;
    if (!open) {
      // Enter and Space already press the button.
      if (key !== "ArrowDown" && key !== "ArrowUp") return;
      show();
    } else if (key === "ArrowDown") setActive(Math.min(active + 1, options.length - 1));
    else if (key === "ArrowUp") setActive(Math.max(active - 1, 0));
    else if (key === "Home") setActive(0);
    else if (key === "End") setActive(options.length - 1);
    else if (key === "Enter" || key === " ") choose(active);
    else if (key === "Escape") setOpen(false);
    else return;
    event.preventDefault();
  };

  return (
    <div ref={box} className="relative">
      <span id={`${id}-label`} className={LABEL}>
        {label}
      </span>
      <button
        type="button"
        role="combobox"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        aria-labelledby={`${id}-label ${id}-value`}
        aria-activedescendant={open ? `${id}-${active}` : undefined}
        className={`${CONTROL} flex! items-center justify-between gap-3 text-left`}
        onClick={() => (open ? setOpen(false) : show())}
        onKeyDown={onKeyDown}
        onBlur={() => setOpen(false)}
      >
        <span id={`${id}-value`}>{options[chosen].label}</span>
        <Icon name="down" className={`size-5 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      <ul
        id={`${id}-list`}
        role="listbox"
        aria-labelledby={`${id}-label`}
        hidden={!open}
        className="absolute inset-x-0 top-full z-10 mt-1 overflow-hidden rounded-sm border border-field bg-white shadow-lg"
      >
        {options.map((option, index) => (
          <li
            key={option.value}
            id={`${id}-${index}`}
            role="option"
            aria-selected={index === chosen}
            className={`flex min-h-12 cursor-pointer items-center justify-between gap-3 px-3 py-2 ${
              index === active ? "bg-tint" : ""
            } ${index === chosen ? "font-semibold text-brand" : ""}`}
            // Keeps focus on the button, whose blur would close the list before the click.
            onMouseDown={(event) => event.preventDefault()}
            onMouseEnter={() => setActive(index)}
            onClick={() => choose(index)}
          >
            {option.label}
            {index === chosen && <Icon name="tick" />}
          </li>
        ))}
      </ul>
    </div>
  );
}

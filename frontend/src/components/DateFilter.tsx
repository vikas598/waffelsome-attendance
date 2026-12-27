import { useEffect, useState } from "react";

import { Field } from "./ui";

/** A date filter that waits for a whole date: typing a year passes through 0002, 0020… */
export default function DateFilter({
  label,
  value,
  min,
  onPick,
}: {
  label: string;
  value: string;
  min?: string;
  onPick: (date: string) => void;
}) {
  const [typed, setTyped] = useState(value);
  useEffect(() => setTyped(value), [value]);

  return (
    <Field
      label={label}
      type="date"
      min={min}
      value={typed}
      onChange={(event) => {
        const date = event.target.value;
        setTyped(date);
        // An empty value is the field being cleared.
        if (!date || date >= "2000-01-01") onPick(date);
      }}
    />
  );
}

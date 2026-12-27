import { monthName, shiftMonth } from "../employee/format";
import { Button } from "./ui";

/** Steps through months up to the current one. */
export default function MonthNav({
  month,
  current,
  onChange,
}: {
  month: string;
  current: string;
  onChange: (month: string) => void;
}) {
  return (
    <div className="flex items-center justify-between gap-2">
      <Button variant="plain" onClick={() => onChange(shiftMonth(month, -1))}>
        Earlier
      </Button>
      <h2 className="text-lg font-bold">{monthName(month)}</h2>
      <Button
        variant="plain"
        disabled={month >= current}
        onClick={() => onChange(shiftMonth(month, 1))}
      >
        Later
      </Button>
    </div>
  );
}

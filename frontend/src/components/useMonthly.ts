import { useEffect, useState } from "react";

import { useLoad } from "./hooks";

/**
 * A monthly endpoint. With no month chosen the server answers for the current one, whatever the
 * computer's clock says, and that answer is what stops "Later" from going past it.
 */
export function useMonthly<T extends { month: string }>(path: string, query = "") {
  const [chosen, setChosen] = useState("");
  const [current, setCurrent] = useState("");
  const params = new URLSearchParams(query);
  if (chosen) params.set("month", chosen);
  const load = useLoad<T>(`${path}?${params}`);

  useEffect(() => {
    if (!chosen && load.data) setCurrent(load.data.month.slice(0, 7));
  }, [chosen, load.data]);

  return { ...load, month: chosen || current, current, setMonth: setChosen };
}

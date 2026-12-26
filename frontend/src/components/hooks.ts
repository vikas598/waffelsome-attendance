import { useCallback, useEffect, useState, type FormEvent } from "react";

import { api } from "../api/client";

/** Loads a GET endpoint and lets the screen load it again after a change. */
export function useLoad<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");

  const reload = useCallback(async () => {
    try {
      setData(await api<T>(path));
      setError("");
    } catch (failure) {
      setError((failure as Error).message);
    }
  }, [path]);

  useEffect(() => {
    setData(null);
    void reload();
  }, [reload]);

  return { data, error, reload, setData };
}

/** Runs one action at a time and keeps its error or success message. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  const run = async (action: () => Promise<unknown>, success = "") => {
    setBusy(true);
    setError("");
    setDone("");
    try {
      await action();
      setDone(success);
      return true;
    } catch (failure) {
      setError((failure as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  };

  const submit =
    (action: () => Promise<unknown>, success = "") =>
    (event: FormEvent) => {
      event.preventDefault();
      void run(action, success);
    };

  return { busy, error, done, run, submit };
}

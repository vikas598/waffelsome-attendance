import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import { api, ApiError } from "../api/client";
import { connectionBack, connectionLost } from "./Connection";

/** Loads a GET endpoint and lets the screen load it again after a change. */
export function useLoad<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  // Only the newest request may answer: stepping through months quickly starts several.
  const latest = useRef(0);
  const loaded = useRef(false);

  const reload = useCallback(async () => {
    const request = ++latest.current;
    try {
      const answer = await api<T>(path);
      if (request !== latest.current) return;
      loaded.current = true;
      setData(answer);
      setError("");
      connectionBack(reload);
    } catch (failure) {
      if (request !== latest.current) return;
      setError((failure as Error).message);
      // A failed refresh does not cover what is already on the screen.
      if (!loaded.current && failure instanceof ApiError && failure.code === "OFFLINE") {
        connectionLost(reload);
      } else {
        connectionBack(reload);
      }
    }
  }, [path]);

  useEffect(() => {
    loaded.current = false;
    setData(null);
    void reload();
    return () => {
      // An answer that comes after the screen has moved on counts for nothing.
      latest.current++;
      connectionBack(reload);
    };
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

/** Loads again on a timer, and on coming back to the tab. A hidden tab asks for nothing. */
export function usePolling(reload: () => Promise<void>, every: number) {
  useEffect(() => {
    const refresh = () => {
      if (document.visibilityState === "visible") void reload();
    };
    const timer = window.setInterval(refresh, every);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [reload, every]);
}

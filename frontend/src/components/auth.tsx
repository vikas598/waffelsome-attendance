import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { Navigate } from "react-router-dom";

import { api, ApiError, refreshSession, setAccessToken, setSignedOutListener } from "../api/client";
import type { Me, Role } from "../api/types";
import { CONNECTION_CARD, ConnectionBox, ConnectionDialog } from "./Connection";
import Loader, { PageWaffle } from "./Loader";

type Token = { access_token: string };

/** The link to a person's photo works for an hour. */
const PHOTO_LINK_MS = 55 * 60_000;

type Auth = {
  me: Me | null;
  reload: () => Promise<void>;
  /** Asks for a new link to the photo, if the last one has run out. */
  renewPhoto: () => void;
  signIn: (phone: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  changePassword: (current: string, next: string) => Promise<void>;
};

const AuthContext = createContext<Auth | null>(null);

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth must be used inside AuthProvider.");
  return auth;
}

export function homeFor(me: Me): string {
  return me.role === "admin" ? "/admin" : "/";
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [starting, setStarting] = useState(true);
  const [startError, setStartError] = useState<Error | null>(null);

  const loadedAt = useRef(0);
  const reload = useCallback(async () => {
    loadedAt.current = Date.now();
    setMe(await api<Me>("/me"));
  }, []);

  const start = useCallback(async () => {
    setStarting(true);
    setStartError(null);
    try {
      if (await refreshSession()) await reload();
    } catch (error) {
      setStartError(error as Error);
    } finally {
      setStarting(false);
    }
  }, [reload]);

  useEffect(() => {
    setSignedOutListener(() => setMe(null));
    void start();
  }, [start]);

  const applyToken = async ({ access_token }: Token) => {
    setAccessToken(access_token);
    await reload();
  };

  const auth: Auth = {
    me,
    reload,
    renewPhoto: () => {
      // A photo that fails sooner is not going to work with another link either.
      if (Date.now() - loadedAt.current < PHOTO_LINK_MS) return;
      // Without a connection the first letter of the name stays, which is good enough.
      reload().catch(() => undefined);
    },
    signIn: async (phone, password) =>
      applyToken(await api<Token>("/auth/login", { method: "POST", body: { phone, password } })),
    signOut: async () => {
      await api("/auth/logout", { method: "POST" });
      setAccessToken(null);
      setMe(null);
    },
    changePassword: async (current, next) =>
      applyToken(
        await api<Token>("/auth/change-password", {
          method: "POST",
          body: { current_password: current, new_password: next },
        }),
      ),
  };

  let screen = <AuthContext.Provider value={auth}>{children}</AuthContext.Provider>;
  if (starting) screen = <Loader />;
  else if (startError) {
    screen = (
      <div className="flex min-h-dvh items-center justify-center">
        <div className={CONNECTION_CARD}>
          <ConnectionBox
            fault={!(startError instanceof ApiError && startError.code === "OFFLINE")}
            onRetry={() => void start()}
          />
        </div>
      </div>
    );
  }
  // Here, above every screen, so it keeps turning while one screen gives way to the next.
  return (
    <>
      <PageWaffle />
      <ConnectionDialog />
      {screen}
    </>
  );
}

/** Sends people to the right place. The backend enforces the same rules on every request. */
export function RequireUser({ role, children }: { role?: Role; children: ReactNode }) {
  const { me } = useAuth();
  if (!me) return <Navigate to="/login" replace />;
  if (role && me.must_change_password) return <Navigate to="/change-password" replace />;
  if (role && me.role !== role) return <Navigate to={homeFor(me)} replace />;
  return children;
}

import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "./auth";

export function Shell({ children, nav, wide = false }: {
  children: ReactNode;
  nav?: ReactNode;
  wide?: boolean;
}) {
  const { me, signOut } = useAuth();
  const width = wide ? "max-w-4xl" : "max-w-md";

  return (
    <>
      <header className="waffle-band">
        <div className={`mx-auto flex flex-wrap items-center justify-between gap-3 px-4 py-4 ${width}`}>
          <p className="rounded-md bg-syrup px-3 py-1 text-lg font-extrabold text-white">
            Wafflesome
          </p>
          {me && (
            <div className="flex items-center gap-3 rounded-md bg-white px-3 py-1 text-sm">
              <Link to="/change-password" className="underline">
                Password
              </Link>
              <button type="button" className="min-h-9 underline" onClick={() => void signOut()}>
                Sign out
              </button>
            </div>
          )}
        </div>
      </header>
      {nav}
      <main className={`mx-auto space-y-6 px-4 py-6 ${width}`}>{children}</main>
    </>
  );
}

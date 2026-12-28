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
      {/* White once signed in; the red band with a white logo greets everyone else. */}
      <header className={me ? "border-b border-line bg-white" : "bg-brand"}>
        <div
          className={`mx-auto flex flex-wrap items-center gap-3 px-4 ${
            me ? "justify-between py-3" : "justify-center py-10"
          } ${width}`}
        >
          <img
            src="/secondary-logo.png"
            alt="Wafflesome"
            width={440}
            height={184}
            className={me ? "h-12 w-auto" : "h-24 w-auto brightness-0 invert"}
          />
          {me && (
            <div className="flex items-center gap-4 text-sm font-medium">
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

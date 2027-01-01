import type { ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";

import { BottomBar, SideMenu, type MenuGroup } from "./AppNav";
import { useAuth } from "./auth";
import { Avatar } from "./ui";

/**
 * The frame of every screen. Signed out, the brand's red side sits beside the form. Signed in,
 * there is a slim bar on top and, with a menu, a side menu or a bottom tab bar. The person's
 * photo opens their profile: at the foot of the side menu, or in the corner of a phone.
 */
export function Shell({ children, menu }: { children: ReactNode; menu?: MenuGroup[] }) {
  const { me, signOut, renewPhoto } = useAuth();

  if (!me) {
    return (
      <div className="min-h-dvh lg:grid lg:grid-cols-2">
        <header className="flex items-center justify-center bg-brand px-4 pt-[calc(2.5rem+var(--top-space))] pb-10 lg:sticky lg:top-0 lg:h-dvh">
          <img
            src="/secondary-logo.png"
            alt="Wafflesome"
            width={440}
            height={184}
            className="h-24 w-auto brightness-0 invert lg:h-44"
          />
        </header>
        <main className="mx-auto w-full max-w-md space-y-6 self-center px-4 py-8">{children}</main>
      </div>
    );
  }

  const account = (
    <div className="flex items-center gap-4 text-sm font-medium">
      <Link to="/change-password" className="flex min-h-11 items-center underline">
        Password
      </Link>
      <button
        type="button"
        className="min-h-11 cursor-pointer underline"
        onClick={() => void signOut()}
      >
        Sign out
      </button>
    </div>
  );
  const profile = me.role === "admin" ? "/admin/profile" : "/profile";
  const card = (
    <NavLink
      to={profile}
      className={({ isActive }) =>
        `press flex items-center gap-3 border-t border-line px-4 py-3 ${
          isActive ? "bg-tint" : "hover:bg-cream"
        }`
      }
    >
      <Avatar name={me.full_name} src={me.photo_url} onFail={renewPhoto} />
      <span className="min-w-0">
        <span className="block truncate text-sm font-semibold">{me.full_name}</span>
        <span className="block truncate text-xs text-muted">
          {me.role === "admin" ? "Admin" : me.employee_code}
        </span>
      </span>
    </NavLink>
  );

  return (
    <>
      <header className="sticky top-0 z-20 flex h-[calc(4rem+var(--top-space))] items-center justify-between gap-3 border-b border-line bg-white px-4 pt-[var(--top-space)]">
        <img
          src="/secondary-logo.png"
          alt="Wafflesome"
          width={440}
          height={184}
          className="h-11 w-auto"
        />
        {menu ? (
          // Password and Sign out are on the profile page.
          <Link to={profile} aria-label="Your profile" className="rounded-full lg:hidden">
            <Avatar name={me.full_name} src={me.photo_url} onFail={renewPhoto} />
          </Link>
        ) : (
          account
        )}
      </header>
      {menu ? (
        <>
          <div className="lg:flex">
            <SideMenu groups={menu} footer={card} />
            <main className="mx-auto w-full max-w-6xl min-w-0 space-y-6 px-4 pt-6 pb-[calc(6rem+env(safe-area-inset-bottom))] lg:px-8 lg:pb-8">
              {children}
            </main>
          </div>
          <BottomBar groups={menu} />
        </>
      ) : (
        <main className="mx-auto max-w-md space-y-6 px-4 py-6">{children}</main>
      )}
    </>
  );
}

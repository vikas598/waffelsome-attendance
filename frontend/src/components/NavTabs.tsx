import { NavLink } from "react-router-dom";

export type Tab = { to: string; label: string; end?: boolean };

/** A switch between the parts of one screen. */
export function NavTabs({ tabs }: { tabs: Tab[] }) {
  return (
    <nav aria-label="Parts of this screen">
      <ul className="inline-flex max-w-full flex-wrap gap-1 rounded-md border border-line bg-white p-1">
        {tabs.map(({ to, label, end }) => (
          <li key={to}>
            <NavLink
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex min-h-11 items-center rounded px-4 text-sm font-semibold ${
                  isActive ? "bg-brand text-white" : "hover:bg-tint"
                }`
              }
            >
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

import { NavLink } from "react-router-dom";

export type Tab = { to: string; label: string; count?: number; end?: boolean };

export function NavTabs({ tabs, wide = false }: { tabs: Tab[]; wide?: boolean }) {
  return (
    <nav className="border-b border-line">
      <ul className={`mx-auto flex overflow-x-auto px-2 ${wide ? "max-w-4xl sm:flex-wrap" : "max-w-md"}`}>
        {tabs.map(({ to, label, count, end }) => (
          <li key={to} className="relative shrink-0">
            <NavLink
              to={to}
              end={end}
              className={({ isActive }) =>
                `block border-b-4 px-3 py-3 font-semibold ${isActive ? "border-syrup" : "border-transparent"}`
              }
            >
              {label}
              {!!count && (
                <span className="ml-1 rounded-full bg-syrup px-2 text-sm text-white">
                  {count}
                  <span className="sr-only"> unread</span>
                </span>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

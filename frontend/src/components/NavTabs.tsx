import { NavLink } from "react-router-dom";

export type Tab = { to: string; label: string; count?: number; end?: boolean };

export function NavTabs({ tabs, wide = false }: { tabs: Tab[]; wide?: boolean }) {
  return (
    <nav className="border-b border-line bg-white">
      <ul className={`mx-auto flex overflow-x-auto px-2 ${wide ? "max-w-4xl sm:flex-wrap" : "max-w-md"}`}>
        {tabs.map(({ to, label, count, end }) => (
          <li key={to} className="relative shrink-0">
            <NavLink
              to={to}
              end={end}
              className={({ isActive }) =>
                `block border-b-[3px] px-3 py-3 text-sm font-medium ${
                  isActive ? "border-brand text-brand" : "border-transparent"
                }`
              }
            >
              {label}
              {!!count && (
                <span className="ml-1 rounded-full bg-brand px-2 text-xs font-semibold text-white">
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

import { useRef, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";

import Icon, { type IconName } from "./icons";

export type MenuItem = {
  to: string;
  label: string;
  icon: IconName;
  count?: number;
  end?: boolean;
  /** Left out of the bottom bar, and listed under More instead. */
  more?: boolean;
};

export type MenuGroup = { title?: string; items: MenuItem[] };

function Count({ count, className }: { count?: number; className: string }) {
  if (!count) return null;
  return (
    <span className={`rounded-full bg-brand px-1.5 text-xs font-semibold text-white ${className}`}>
      {count}
      <span className="sr-only"> unread</span>
    </span>
  );
}

/** A full-width row, used by the side menu and the More sheet. */
function Row({ item, onClick }: { item: MenuItem; onClick?: () => void }) {
  return (
    <NavLink
      to={item.to}
      end={item.end}
      onClick={onClick}
      className={({ isActive }) =>
        `press flex min-h-11 items-center gap-3 border-l-4 px-4 text-sm font-medium ${
          isActive ? "border-brand bg-tint text-brand" : "border-transparent hover:bg-cream"
        }`
      }
    >
      <Icon name={item.icon} />
      {item.label}
      <Count count={item.count} className="ml-auto" />
    </NavLink>
  );
}

function Groups({ groups, onClick }: { groups: MenuGroup[]; onClick?: () => void }) {
  return groups.map((group, index) => (
    <div key={group.title ?? index} className="py-2">
      {group.title && (
        <p className="px-5 py-1 text-xs font-bold uppercase tracking-widest text-muted">
          {group.title}
        </p>
      )}
      <ul>
        {group.items.map((item) => (
          <li key={item.to}>
            <Row item={item} onClick={onClick} />
          </li>
        ))}
      </ul>
    </div>
  ));
}

/** The menu down the left side of a computer screen, with the person at the bottom. */
export function SideMenu({ groups, footer }: { groups: MenuGroup[]; footer: ReactNode }) {
  return (
    <nav
      aria-label="Menu"
      className="sticky top-[calc(4rem+var(--top-space))] hidden h-[calc(100dvh-4rem-var(--top-space))] w-60 shrink-0 flex-col border-r border-line bg-white lg:flex"
    >
      <div className="min-h-0 flex-1 overflow-y-auto py-2">
        <Groups groups={groups} />
      </div>
      {footer}
    </nav>
  );
}

const TAB =
  "press relative flex min-h-16 w-full flex-col items-center justify-center gap-1 border-t-4 text-[0.6875rem] font-medium";
const tabColour = (active: boolean) =>
  active ? "border-brand text-brand" : "border-transparent text-ink";

/** The tab bar along the bottom of a phone screen, with a sheet for what does not fit. */
export function BottomBar({ groups }: { groups: MenuGroup[] }) {
  const sheet = useRef<HTMLDialogElement>(null);
  const { pathname } = useLocation();
  const items = groups.flatMap((group) => group.items);
  const rest = groups
    .map((group) => ({ ...group, items: group.items.filter((item) => item.more) }))
    .filter((group) => group.items.length > 0);
  const inRest = rest.some((group) => group.items.some((item) => pathname.startsWith(item.to)));
  const close = () => sheet.current?.close();

  return (
    <nav
      aria-label="Menu"
      className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-white pb-[env(safe-area-inset-bottom)] lg:hidden"
    >
      <ul className="mx-auto flex max-w-xl">
        {items
          .filter((item) => !item.more)
          .map((item) => (
            <li key={item.to} className="min-w-0 flex-1">
              <NavLink
                to={item.to}
                end={item.end}
                className={({ isActive }) => `${TAB} ${tabColour(isActive)}`}
              >
                <Icon name={item.icon} />
                {item.label}
                <Count count={item.count} className="absolute top-1 left-1/2 ml-1" />
              </NavLink>
            </li>
          ))}
        {rest.length > 0 && (
          <li className="min-w-0 flex-1">
            <button
              type="button"
              aria-haspopup="dialog"
              className={`${TAB} cursor-pointer ${tabColour(inRest)}`}
              onClick={() => sheet.current?.showModal()}
            >
              <Icon name="more" />
              More
            </button>
          </li>
        )}
      </ul>
      {rest.length > 0 && (
        <dialog
          ref={sheet}
          aria-label="More"
          // A tap on the dimmed page behind closes it.
          onClick={(event) => event.target === sheet.current && close()}
          className="inset-0 mt-auto max-h-[80dvh] w-full max-w-none rounded-t-lg bg-white text-ink backdrop:bg-ink/50"
        >
          <div className="pb-[env(safe-area-inset-bottom)]">
            <Groups groups={rest} onClick={close} />
            <div className="flex justify-end border-t border-line px-5 py-3">
              <button type="button" className="min-h-11 cursor-pointer underline" onClick={close}>
                Close
              </button>
            </div>
          </div>
        </dialog>
      )}
    </nav>
  );
}

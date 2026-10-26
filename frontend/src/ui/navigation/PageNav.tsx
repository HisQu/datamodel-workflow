import type { ReactNode } from "react";
import { NavLink } from "react-router";
import { classNames } from "../styles/classNames";

export interface NavPage {
  readonly path: string;
  readonly label: string;
  /** Active only on exactly this path, not on the paths below it. */
  readonly end?: boolean;
}

interface PageNavProps {
  /** Names the navigation for screen readers. */
  label: string;
  pages: readonly NavPage[];
  /** At the right end, such as a link to the guide. */
  trailing?: ReactNode;
}

/** The pages of one area as links, one route each (UX-29): the profile and Administration. */
export default function PageNav({ label, pages, trailing }: PageNavProps) {
  return (
    <nav aria-label={label} className="flex flex-wrap items-center gap-2">
      {pages.map((page) => (
        <NavLink
          key={page.path}
          to={page.path}
          end={page.end}
          className={({ isActive }) => classNames("app-nav-item px-3 py-1.5 text-sm font-semibold", isActive && "app-nav-item-active")}
        >
          {page.label}
        </NavLink>
      ))}
      {trailing}
    </nav>
  );
}

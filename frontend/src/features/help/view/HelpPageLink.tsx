import type { ReactNode } from "react";
import { Link, useLocation } from "react-router";
import { helpPlaceHref, type HelpPlace } from "../helpArticles";

interface HelpPageLinkProps {
  place: HelpPlace;
  children: ReactNode;
  className?: string;
  "aria-current"?: "page" | "location";
  onClick?: () => void;
}

/** A link from one help page to another; help keeps the page it was opened from. */
export default function HelpPageLink({ place, children, ...linkProps }: HelpPageLinkProps) {
  const state: unknown = useLocation().state;
  return (
    <Link to={helpPlaceHref(place)} state={state} {...linkProps}>
      {children}
    </Link>
  );
}

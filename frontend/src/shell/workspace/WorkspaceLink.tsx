import type { AnchorHTMLAttributes, MouseEvent, ReactNode } from "react";
import { useWorkspace } from "./useWorkspace";
import type { AppPath, Placement } from "./workspaceTypes";

interface WorkspaceLinkProps extends Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href"> {
  readonly route: AppPath;
  /** Plain content follows the account preference; explicit commands name their placement. */
  readonly placement?: Placement;
  /** Its accessible name where its text alone doesn't say what it opens. */
  readonly ariaLabel?: string;
  readonly children: ReactNode;
}

/**
 * A link to a page of this app that a plain click opens in a chosen place, such as a result
 * beside its document (D-07). It is a real link, so Ctrl, Cmd and middle click open it in a new
 * tab and Alt+click beside, as every link does (F90 Q2, TR-B4-02); the workspace handles those
 * before this click.
 */
export default function WorkspaceLink({
  route,
  placement = "content",
  ariaLabel,
  children,
  onClick,
  ...attributes
}: WorkspaceLinkProps) {
  const workspace = useWorkspace();
  const openPlain = (event: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(event);
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.ctrlKey ||
      event.metaKey ||
      event.shiftKey ||
      event.altKey ||
      (attributes.target !== undefined && attributes.target !== "_self")
    )
      return;
    event.preventDefault();
    workspace.open(route, { placement });
  };
  return (
    <a
      {...attributes}
      href={workspace.addressOf(route)}
      aria-label={ariaLabel ?? attributes["aria-label"]}
      onClick={openPlain}
    >
      {children}
    </a>
  );
}

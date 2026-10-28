import type { MouseEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import ReviewInboxBadge from "../../features/reviews/inbox/ReviewInboxBadge";
import HostOfferBadge from "../../features/threads/hosting/HostOfferBadge";
import { classNames } from "../../ui/styles/classNames";
import { APP_SECTIONS } from "../appSections";
import { sectionMarks } from "./sectionMarks";
import type { WorkspaceOwner } from "./useWorkspaceOwner";
import { splitAddress } from "./workspaceAddress";

/** A plain click; a modified one (new tab, new window) follows the link as usual. */
function isPlainClick(event: MouseEvent): boolean {
  return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
}

/**
 * The one section bar (F22, WA-10). A click replaces the pane last worked in. Both open
 * sections are filled; the active pane's is brighter and, in split view, outlined; a small
 * "L" or "R" says which pane shows it. A divider bounds each section, so a two-word name
 * reads as one (F65).
 */
export default function SectionBar({ owner }: { owner: WorkspaceOwner }) {
  const { t } = useTranslation();
  const { side, active } = owner.state;
  const splitOpen = side !== null;
  const marks = sectionMarks(owner.mainPath, side, active);

  return (
    <nav className="flex min-w-0 items-center overflow-x-auto" aria-label={t("shell.sectionsNavigation")}>
      <div className="app-topbar-view-switch">
        {APP_SECTIONS.map((section) => {
          const mark = marks.get(section.id) ?? { left: false, right: false, active: false };
          const inSide = active === "side" && splitOpen;
          return (
            <Link
              key={section.id}
              to={inSide ? section.path : splitAddress(section.path, side)}
              onClick={(event) => {
                if (isPlainClick(event)) {
                  event.preventDefault();
                  owner.openSection(section.path);
                }
              }}
              aria-current={mark.active ? "page" : undefined}
              className={classNames(
                "app-topbar-nav-button app-topbar-view-button app-topbar-section relative",
                (mark.left || mark.right) && "app-topbar-nav-button-open",
                mark.active && "app-topbar-nav-button-active",
                mark.active && splitOpen && "app-topbar-nav-button-active-pane",
                // Room for the corner letter, so it never covers the name.
                splitOpen && mark.left && "pl-3",
                splitOpen && mark.right && "pr-3",
              )}
            >
              {t(section.labelKey)}
              {section.id === "threads" ? <HostOfferBadge /> : null}
              {section.id === "threads" ? <ReviewInboxBadge /> : null}
              {splitOpen && mark.left ? <PaneMarker letter="L" label={t("shell.pane.left")} side="left" /> : null}
              {splitOpen && mark.right ? <PaneMarker letter="R" label={t("shell.pane.right")} side="right" /> : null}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}

function PaneMarker({ letter, label, side }: { letter: string; label: string; side: "left" | "right" }) {
  return (
    <>
      <span aria-hidden="true" className={classNames("app-topbar-pane-marker", side === "left" ? "left-1" : "right-1")}>
        {letter}
      </span>
      <span className="sr-only">{label}</span>
    </>
  );
}

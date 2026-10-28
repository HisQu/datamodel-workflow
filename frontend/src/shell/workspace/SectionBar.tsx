import type { MouseEvent } from "react";
import { useTranslation } from "react-i18next";
import ReviewInboxBadge from "../../features/reviews/inbox/ReviewInboxBadge";
import HostOfferBadge from "../../features/threads/hosting/HostOfferBadge";
import { classNames } from "../../ui/styles/classNames";
import { APP_SECTIONS, sectionOfPath } from "../appSections";
import type { WorkspaceOwner } from "./useWorkspaceOwner";
import { pathnameOf } from "./workspaceAddress";

/**
 * The one section bar (F22, F90 Q3). A click focuses the newest tab of that section, or opens
 * one; Ctrl+click or a middle click always opens a new tab. A section with an open tab is
 * filled, the active tab's section brighter. A divider bounds each section, so a two-word
 * name reads as one (F65).
 */
export default function SectionBar({ owner }: { owner: WorkspaceOwner }) {
  const { t } = useTranslation();
  const { activeLocation, openRoutes } = owner.snapshot;
  const activeSection = sectionOfPath(activeLocation.pathname);
  const openSections = new Set(openRoutes.map((route) => sectionOfPath(pathnameOf(route))));
  const open = (path: string, event: MouseEvent) => {
    event.preventDefault();
    owner.controller.openSection(path, event.button === 1 || event.ctrlKey || event.metaKey);
  };

  return (
    <nav className="flex min-w-0 items-center overflow-x-auto" aria-label={t("shell.sectionsNavigation")}>
      <div className="app-topbar-view-switch">
        {APP_SECTIONS.map((section) => (
          <a
            key={section.id}
            href={section.path}
            onClick={(event) => { if (event.button === 0) open(section.path, event); }}
            onAuxClick={(event) => { if (event.button === 1) open(section.path, event); }}
            aria-current={section.id === activeSection ? "page" : undefined}
            className={classNames(
              "app-topbar-nav-button app-topbar-view-button app-topbar-section relative",
              openSections.has(section.id) && "app-topbar-nav-button-open",
              section.id === activeSection && "app-topbar-nav-button-active",
            )}
          >
            {t(section.labelKey)}
            {section.id === "threads" ? <HostOfferBadge /> : null}
            {section.id === "threads" ? <ReviewInboxBadge /> : null}
          </a>
        ))}
      </div>
    </nav>
  );
}

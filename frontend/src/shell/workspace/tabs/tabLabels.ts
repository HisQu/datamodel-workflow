import { I18nLabelDefaults, TabNode, type Node } from "flexlayout-react";
import type { TFunction } from "i18next";
import { matchPath } from "react-router";
import {
  ArchiveBoxIcon,
  ArrowDownTrayIcon,
  Cog6ToothIcon,
  DocumentIcon,
  ExclamationTriangleIcon,
  FolderIcon,
  LinkIcon,
  PlusIcon,
  Squares2X2Icon,
  UserCircleIcon,
  WrenchScrewdriverIcon,
  ClipboardDocumentCheckIcon,
} from "@heroicons/react/24/outline";
import { APP_SECTIONS, sectionOfPath, type AppSectionId } from "../../appSections";
import { ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import { isOutsideProjects, thingNamedBy } from "../../../shared/routing/routeScopes";
import type { ProjectAnswer } from "../../../projects/projectBelief";
import { isAppPath, placePathnameOf, projectOfAddress } from "../workspaceAddress";
import { tabPlace } from "./tabLayout";

/** The library's own words DMW shows, by its key; the rest are never shown (no pop-out, rename, maximize, pinning, tab groups or the library's own menu). */
const LIBRARY_LABELS: Readonly<Record<string, string>> = {
  "flexlayout.ui.close.tab": "shell.tabs.close",
  "flexlayout.ui.overflow.menu.tooltip": "shell.tabs.more",
  "flexlayout.ui.splitter": "shell.tabs.resize",
  "flexlayout.ui.active.tabset": "shell.tabs.activeGroup",
  "flexlayout.ui.move.tabset": "shell.tabs.moveGroup",
  "flexlayout.ui.error.rendering.component": "shell.tabs.failed",
  "flexlayout.ui.error.rendering.component.retry": "shell.tabs.retry",
};

/** Pages outside the four sections, named by their first path segment. */
export const PAGE_LABELS: Readonly<Record<string, { readonly labelKey: string; readonly icon: typeof PlusIcon }>> = {
  administration: { labelKey: "administration.title", icon: Cog6ToothIcon },
  batches: { labelKey: "shell.tabs.page.batch", icon: ArchiveBoxIcon },
  connections: { labelKey: "profile.title", icon: LinkIcon },
  connectors: { labelKey: "profile.pages.connectors", icon: WrenchScrewdriverIcon },
  "get-started": { labelKey: "profile.pages.connectors", icon: WrenchScrewdriverIcon },
  items: { labelKey: "shell.tabs.page.item", icon: Squares2X2Icon },
  "import-proposals": { labelKey: "shell.tabs.page.importProposal", icon: ArrowDownTrayIcon },
  "new-tab": { labelKey: "shell.tabs.newTab", icon: PlusIcon },
  profile: { labelKey: "profile.title", icon: UserCircleIcon },
  projects: { labelKey: "projects.title", icon: FolderIcon },
  "report-a-problem": { labelKey: "shell.tabs.page.problemReport", icon: ExclamationTriangleIcon },
  reviews: { labelKey: "shell.tabs.page.review", icon: ClipboardDocumentCheckIcon },
};

/** The icon of the kind of page a route shows: its section's, else its page's, else a document's. */
export function routeIcon(route: string): typeof PlusIcon {
  const pathname = placePathnameOf(route);
  return (
    APP_SECTIONS.find(({ id }) => id === sectionOfPath(pathname))?.icon ??
    PAGE_LABELS[pathname.split("/")[1] ?? ""]?.icon ??
    DocumentIcon
  );
}

/** A section's thing while its page loads: the kind of thing, never the title of the section's list beside it (visual review of 25 Nov). */
const SECTION_THING_LABELS: Readonly<Partial<Record<AppSectionId, string>>> = {
  sources: "shell.tabs.page.document",
  threads: "shell.tabs.page.run",
  workflows: "shell.tabs.page.workflow",
};

/** A route's name until its page names itself: the kind of thing it shows in a section, its section, or the kind of page. */
function routeLabel(route: string, t: TFunction): string {
  const pathname = placePathnameOf(route);
  const section = APP_SECTIONS.find(({ id }) => id === sectionOfPath(pathname));
  const thingLabel =
    section === undefined || thingNamedBy(pathname) === null ? undefined : SECTION_THING_LABELS[section.id];
  if (thingLabel !== undefined) return t(thingLabel);
  if (section !== undefined) return t(section.labelKey);
  return t(PAGE_LABELS[pathname.split("/")[1] ?? ""]?.labelKey ?? "app.title");
}

/** Every string the layout shows, in the user's language: a tab's name is its page's title, or its route until the page names itself. */
export function layoutString(key: string, t: TFunction): string {
  const ownKey = LIBRARY_LABELS[key];
  if (ownKey !== undefined) return t(ownKey);
  if (key in I18nLabelDefaults) return I18nLabelDefaults[key] ?? key;
  return isAppPath(key) ? routeLabel(key, t) : key;
}

/** A tab as the workspace keeps it: its route, and its saved title (the route until its page names itself). */
interface SavedTab {
  readonly route: string;
  readonly name: string;
}

/**
 * What the strip and the switcher call an open tab, by what the window believes about its project (Q-37; GS-8): its
 * saved title until the window has any answer about that project (a fresh load names its tabs as before), then
 * while the project is believed open; once it is refused, only the kind of page its route shows. A page outside
 * every project keeps its title. A tab without a place names nothing.
 */
export function tabLabel(
  tab: Node | undefined,
  believed: (projectId: string) => ProjectAnswer | null,
  t: TFunction,
): string {
  const place = tab instanceof TabNode ? tabPlace(tab) : null;
  if (!(tab instanceof TabNode) || place === null) return t("app.title");
  return savedOrKind(
    { route: place.route, name: tab.getName() },
    (projectId) => believed(projectId)?.kind !== "refused",
    t,
  );
}

/**
 * What Recently closed calls a closed tab: its saved title where it can name nothing the person
 * may not see now (a page outside every project, or one of a project they can open:
 * `projectName` knows it); otherwise only the kind of page its route shows, so a project the
 * person can't open is named nowhere (Q-37), also by a title saved before addresses named it.
 */
export function closedTabLabel(
  closed: SavedTab,
  projectName: (projectId: string) => string | null,
  t: TFunction,
): string {
  return savedOrKind(closed, (projectId) => projectName(projectId) !== null, t);
}

/**
 * `tab`'s saved title where `mayName` lets it name its route's project, or where the route is outside every project;
 * else the kind of page. The old settings address `/projects/<project>/settings` names its project too; an address
 * from before Q-37 names none, so its title may name any.
 */
function savedOrKind(tab: SavedTab, mayName: (projectId: string) => boolean, t: TFunction): string {
  const pathname = placePathnameOf(tab.route);
  const project =
    projectOfAddress(tab.route) ??
    matchPath(ROUTE_PATTERNS.legacyProjectSettings, pathname)?.params["projectId"] ??
    null;
  const named = project === null ? isOutsideProjects(pathname) : mayName(project);
  return layoutString(named ? tab.name : tab.route, t);
}

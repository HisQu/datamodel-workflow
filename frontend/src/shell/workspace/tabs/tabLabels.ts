import { I18nLabelDefaults } from "flexlayout-react";
import type { TFunction } from "i18next";
import { APP_SECTIONS, sectionOfPath } from "../../appSections";
import { isAppPath, pathnameOf } from "../workspaceAddress";

/** The library's own words DMW shows, by its key; the rest are never shown (no pop-out, rename, pinning or tab groups). */
const LIBRARY_LABELS: Readonly<Record<string, string>> = {
  "flexlayout.ui.close.tab": "shell.tabs.close",
  "flexlayout.ui.maximize.tabset": "shell.tabs.maximize",
  "flexlayout.ui.restore.tabset": "shell.tabs.restore",
  "flexlayout.ui.menu.maximize": "shell.tabs.maximize",
  "flexlayout.ui.menu.restore": "shell.tabs.restore",
  "flexlayout.ui.overflow.menu.tooltip": "shell.tabs.more",
  "flexlayout.ui.splitter": "shell.tabs.resize",
  "flexlayout.ui.active.tabset": "shell.tabs.activeGroup",
  "flexlayout.ui.move.tabset": "shell.tabs.moveGroup",
  "flexlayout.ui.menu.split": "shell.tabs.split",
  "flexlayout.ui.menu.close.others": "shell.tabs.closeOthers",
  "flexlayout.ui.menu.close.right": "shell.tabs.closeRight",
  "flexlayout.ui.menu.close.all": "shell.tabs.closeAll",
  "flexlayout.ui.error.rendering.component": "shell.tabs.failed",
  "flexlayout.ui.error.rendering.component.retry": "shell.tabs.retry",
};

/** Pages outside the four sections, named by their first path segment. */
const PAGE_LABELS: Readonly<Record<string, string>> = {
  administration: "administration.title",
  batches: "shell.tabs.page.batch",
  connections: "shell.account.profile",
  connectors: "shell.account.connectors",
  "get-started": "shell.account.connectors",
  items: "shell.tabs.page.item",
  "import-proposals": "shell.tabs.page.importProposal",
  profile: "shell.account.profile",
  projects: "projects.title",
  "report-a-problem": "shell.tabs.page.problemReport",
  reviews: "shell.tabs.page.review",
};

/** A route's name until its page names itself: its section, or the kind of page. */
function routeLabel(route: string, t: TFunction): string {
  const pathname = pathnameOf(route);
  const section = APP_SECTIONS.find(({ id }) => id === sectionOfPath(pathname));
  if (section !== undefined) return t(section.labelKey);
  return t(PAGE_LABELS[pathname.split("/")[1] ?? ""] ?? "app.title");
}

/** Every string the layout shows, in the user's language: a tab's name is its page's title, or its route until the page names itself. */
export function layoutString(key: string, t: TFunction): string {
  const ownKey = LIBRARY_LABELS[key];
  if (ownKey !== undefined) return t(ownKey);
  if (key in I18nLabelDefaults) return I18nLabelDefaults[key] ?? key;
  return isAppPath(key) ? routeLabel(key, t) : key;
}

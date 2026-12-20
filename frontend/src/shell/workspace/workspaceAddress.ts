/**
 * Paths of this app, and the split view's old address (WA-2): before tabs (F90) the second
 * page was the query parameter `split`. Such links still open once, the second page beside
 * the first (`legacyLinks.ts`). Pure, so the rules are tested in one place.
 */
import { HOME_PATH, placeAddress, projectAddressOf, ROUTE_PATTERNS } from "../../shared/routing/appPaths";
import { isOutsideProjects } from "../../shared/routing/routeScopes";
import { APP_SECTIONS, sectionOfPath } from "../appSections";
import type { AppPath, TabId } from "./workspaceTypes";

export const SPLIT_PARAMETER = "split";

/** The window history entry's state; Back across tabs can undo a step kept by a draft guard. */
export interface WindowEntryState {
  readonly dmwTab: TabId;
  readonly dmwEntry: number;
}

/** The workspace's own state in a window history entry, where it has any. */
export function entryStateOf(location: { readonly state: unknown }): Partial<WindowEntryState> {
  const state = location.state as Partial<WindowEntryState> | null;
  return {
    ...(typeof state?.dmwTab === "string" ? { dmwTab: state.dmwTab } : {}),
    ...(typeof state?.dmwEntry === "number" ? { dmwEntry: state.dmwEntry } : {}),
  };
}

/** Where the window's history shows the workspace: a tab, its route, and its history entry. */
export interface ShownEntry {
  readonly tab: TabId;
  readonly path: AppPath;
  readonly entry: number;
}

/** Where an address points: `pathname`, `search` (with `?`) and `hash` (with `#`), as React Router's location. */
export interface AddressParts {
  readonly pathname: string;
  readonly search: string;
  readonly hash: string;
}

/** An app path's three address parts, as React Router's location. */
export function pathParts(path: string): AddressParts {
  const url = new URL(path, "http://app.invalid");
  return { pathname: url.pathname, search: url.search, hash: url.hash };
}

/**
 * Whether `path` is a path of this app: it starts with one `/`, so it can name no other
 * site (`//host`, `/\host`) and no scheme, and holds no control characters.
 */
export function isAppPath(path: string): boolean {
  for (let index = 0; index < path.length; index++) {
    const code = path.charCodeAt(index);
    if (code < 0x20 || code === 0x7f) {
      return false;
    }
  }
  return path.startsWith("/") && !path.startsWith("//") && !path.startsWith("/\\");
}

/** `path` without a `split` of its own: an old side page never opens a third one. */
export function withoutNestedSplit(path: string): string {
  const url = new URL(path, "http://app.invalid");
  url.searchParams.delete(SPLIT_PARAMETER);
  return `${url.pathname}${url.search}${url.hash}`;
}

/** The side page an old address names, or `null` when it names none or a path outside the app. */
export function sidePathOf(search: string): string | null {
  const path = new URLSearchParams(search).get(SPLIT_PARAMETER);
  return path !== null && isAppPath(path) ? withoutNestedSplit(path) : null;
}

/** The path part of an app path, without its query and fragment. */
export function pathnameOf(path: string): string {
  return new URL(path, "http://app.invalid").pathname;
}

/** The page's own path part, without the project its address names (`/p/<project>`, Q-37): what names its section and kind. */
export function placePathnameOf(path: string): string {
  return pathnameOf(projectAddressOf(path)?.place ?? path);
}

/** The project a tab's address names, or `null` for a page outside every project and an address from before Q-37. */
export function projectOfAddress(path: string): string | null {
  return projectAddressOf(path)?.projectSegment ?? null;
}

/**
 * The one form of an address the workspace keeps (Q-37): a page outside every project loses
 * the project a tab's router put before it, and an address followed inside a project's
 * router names the project it named itself.
 */
export function canonicalAddress(path: string): string {
  const named = projectAddressOf(path);
  if (named === null) return path;
  return isOutsideProjects(pathnameOf(named.place)) ? named.place : placeAddress(named.projectSegment, named.place);
}

/**
 * Where `route` opens from a tab in project `tabProject`: a place a page built (`appPaths`)
 * is in the tab's own project, as its links are; an address that names a project, or a page
 * outside every project, stays as it is. From a tab outside every project a place stays
 * without one, and its page finds the project (`PlaceGate`).
 */
export function addressFrom(tabProject: string | null, route: string): string {
  const address = canonicalAddress(route);
  if (tabProject === null || projectAddressOf(address) !== null || isOutsideProjects(pathnameOf(address)))
    return address;
  return placeAddress(tabProject, address);
}

/** The main page of an old address, without its side page. */
export function mainPathOf(address: AddressParts): string {
  const parameters = new URLSearchParams(address.search);
  parameters.delete(SPLIT_PARAMETER);
  const search = parameters.toString();
  return `${address.pathname}${search === "" ? "" : `?${search}`}${address.hash}`;
}

/** The place in a tab's address, as its router (whose basename is the project) navigates. */
export function placeIn(address: AppPath): AppPath {
  return projectAddressOf(address)?.place ?? address;
}

/** Where a tab on page `pathname` starts in another project: the same section or project page, else the project's start. */
export function startInAnotherProject(pathname: string): AppPath {
  const section = APP_SECTIONS.find(({ id }) => id === sectionOfPath(pathname));
  if (section !== undefined) return section.path;
  const projectPage = [ROUTE_PATTERNS.projectSettings, ROUTE_PATTERNS.projectIssues].find(
    (page) => pathname === page || pathname.startsWith(`${page}/`),
  );
  return projectPage ?? HOME_PATH;
}

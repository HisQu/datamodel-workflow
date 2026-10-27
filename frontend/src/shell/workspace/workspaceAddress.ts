import { ROUTE_PATTERNS } from "../../shared/routing/appPaths";

/**
 * The split view's address (web-app.md WA-2): the main page is the address itself, the side
 * page is the query parameter `split`, a path of this app. Pure, so the rules are tested in
 * one place.
 */
export const SPLIT_PARAMETER = "split";

/** Where an address points: `pathname`, `search` (with `?`) and `hash` (with `#`), as React Router's location. */
export interface AddressParts {
  readonly pathname: string;
  readonly search: string;
  readonly hash: string;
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

/** `path` without a `split` of its own: a side page never opens a third one. */
export function withoutNestedSplit(path: string): string {
  const url = new URL(path, "http://app.invalid");
  url.searchParams.delete(SPLIT_PARAMETER);
  return `${url.pathname}${url.search}${url.hash}`;
}

/** The side page an address names, or `null` when it names none or a path outside the app. */
export function sidePathOf(search: string): string | null {
  const path = new URLSearchParams(search).get(SPLIT_PARAMETER);
  return path !== null && isAppPath(path) ? withoutNestedSplit(path) : null;
}

/** The path part of an app path, without its query and fragment. */
export function pathnameOf(path: string): string {
  return new URL(path, "http://app.invalid").pathname;
}

/** Whether going from `from` to `to` changes only the layout: the main pane stays where it is. */
export function isLayoutOnlyChange(from: AddressParts, to: AddressParts): boolean {
  return mainPathOf(from) === mainPathOf(to);
}

/** A pane's own query: `search` without the layout's `split`. */
export function withoutLayout(search: string): URLSearchParams {
  const parameters = new URLSearchParams(search);
  parameters.delete(SPLIT_PARAMETER);
  return parameters;
}

/** The main page's own address, without the side page. */
export function mainPathOf(address: AddressParts): string {
  const parameters = new URLSearchParams(address.search);
  parameters.delete(SPLIT_PARAMETER);
  const search = parameters.toString();
  return `${address.pathname}${search === "" ? "" : `?${search}`}${address.hash}`;
}

/** `mainPath` with `sidePath` beside it, or alone for `null`. */
export function splitAddress(mainPath: string, sidePath: string | null): string {
  const url = new URL(mainPath, "http://app.invalid");
  if (sidePath === null) {
    url.searchParams.delete(SPLIT_PARAMETER);
  } else {
    url.searchParams.set(SPLIT_PARAMETER, sidePath);
  }
  return `${url.pathname}${url.search}${url.hash}`;
}

/** The history state of the owner's closing navigation: reading it, the split closes (F53). */
const SPLIT_CLOSING_STATE = { dmwSplitClosing: true } as const;

export const splitClosingState = (): typeof SPLIT_CLOSING_STATE => SPLIT_CLOSING_STATE;

/** Whether a location's history state is the owner's close. */
export function isSplitClosing(state: unknown): boolean {
  return typeof state === "object" && state !== null && (state as Partial<typeof SPLIT_CLOSING_STATE>).dmwSplitClosing === true;
}

/** What opens beside a page by default: the sources, or the ontology beside the sources. */
export function defaultSidePath(mainPathname: string): string {
  const sources = ROUTE_PATTERNS.sources;
  const onSources = mainPathname === sources || mainPathname.startsWith(`${sources}/`);
  return onSources ? ROUTE_PATTERNS.ontology : sources;
}

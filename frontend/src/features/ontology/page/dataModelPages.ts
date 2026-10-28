import { matchPath } from "react-router";
import { appPaths, ROUTE_PATTERNS } from "../../../shared/routing/appPaths";

/**
 * The Data model page has one navigation level, as v1's (F77): the terms of a model version
 * at the page's own address, with their kinds as its one row. The checks of that version
 * and the releases are pages of their own, opened from the page's header; one extraction
 * result has its page at its deep-link address (H-21); the regests are a prototype kept at
 * their address until the regest viewer moves to Documents (F64, F75). The tabs of F11 are
 * gone.
 */
export type DataModelPage = "terms" | "result" | "checks" | "regests" | "releases";

/** The pages the header can open; a result is opened from where it shows. */
export type LinkedPage = Exclude<DataModelPage, "result">;

/** The pages that show one model version, so the header's version picker applies to them. */
export type VersionedPage = Extract<DataModelPage, "terms" | "checks" | "regests">;

/** The pages with a fixed path segment; the terms are the page's own address and a version below it. */
const FIXED_PAGE_PATTERNS = [
  ["result", ROUTE_PATTERNS.extraction],
  ["checks", ROUTE_PATTERNS.ontologyChecks],
  ["regests", ROUTE_PATTERNS.regests],
  ["releases", ROUTE_PATTERNS.releases],
] as const satisfies readonly (readonly [DataModelPage, string])[];

/** The page a path shows. */
export function dataModelPageOfPath(pathname: string): DataModelPage {
  return FIXED_PAGE_PATTERNS.find(([, path]) => matchPath({ path, end: false }, pathname) !== null)?.[0] ?? "terms";
}

/** Whether the path names one extraction result or one release: those pages read their own
 * resource, so they show without a chosen project. */
export function namesOneResource(pathname: string): boolean {
  return [ROUTE_PATTERNS.extraction, ROUTE_PATTERNS.release].some((path) => matchPath(path, pathname) !== null);
}

export function pageShowsModelVersion(page: DataModelPage): page is VersionedPage {
  return page === "terms" || page === "checks" || page === "regests";
}

/** Where a page opens: the terms, checks and regests keep the chosen model version, if any. */
export function dataModelPagePath(page: LinkedPage, version: string | null): string {
  switch (page) {
    case "terms":
      return version === null ? appPaths.ontology() : appPaths.ontology({ version });
    case "checks":
      return appPaths.ontologyChecks(version);
    case "regests":
      return appPaths.regests(version);
    case "releases":
      return appPaths.releases();
  }
}

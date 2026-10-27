import { matchPath } from "react-router";
import { appPaths, ROUTE_PATTERNS } from "../../../shared/routing/appPaths";

/**
 * The tabs of the Data model page (F11, by the proposal's candidate A): the model's terms,
 * the instance data extracted against it, its checks per version, the regests as a
 * prototype (Daniel's viewer, F11 option A; its ideas move into DMW's own ABox view, U7),
 * and its releases.
 */
export type DataModelTab = "model" | "instances" | "checks" | "regests" | "releases";

/** The tabs that show one model version. */
export type VersionedTab = Extract<DataModelTab, "model" | "checks" | "regests">;

export const DATA_MODEL_TABS: readonly DataModelTab[] = ["model", "instances", "checks", "regests", "releases"];

/** The tabs with a fixed path segment; Model is the page's own address and a version below it. */
const FIXED_TAB_PATTERNS = [
  ["instances", ROUTE_PATTERNS.instances],
  ["checks", ROUTE_PATTERNS.ontologyChecks],
  ["regests", ROUTE_PATTERNS.regests],
  ["releases", ROUTE_PATTERNS.releases],
] as const satisfies readonly (readonly [DataModelTab, string])[];

/** The tab a path of the page shows. */
export function dataModelTabOfPath(pathname: string): DataModelTab {
  return FIXED_TAB_PATTERNS.find(([, path]) => matchPath({ path, end: false }, pathname) !== null)?.[0] ?? "model";
}

/** Whether the path names one extraction result or one release: those pages read their own
 * resource, so they show without a chosen project, as they did before the tabs. */
export function namesOneResource(pathname: string): boolean {
  return [ROUTE_PATTERNS.extraction, ROUTE_PATTERNS.release].some((path) => matchPath(path, pathname) !== null);
}

/** The tabs that show one model version, so the header's version picker applies to them. */
export function tabShowsModelVersion(tab: DataModelTab): tab is VersionedTab {
  return tab === "model" || tab === "checks" || tab === "regests";
}

/** Where a tab opens: Model, Checks and Regests keep the chosen model version, if any. */
export function dataModelTabPath(tab: DataModelTab, version: string | null): string {
  switch (tab) {
    case "model":
      return version === null ? appPaths.ontology() : appPaths.ontology({ version });
    case "checks":
      return appPaths.ontologyChecks(version);
    case "regests":
      return appPaths.regests(version);
    case "instances":
      return appPaths.instances();
    case "releases":
      return appPaths.releases();
  }
}

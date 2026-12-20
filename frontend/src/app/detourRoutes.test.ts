import { matchRoutes } from "react-router";
import { expect, it } from "vitest";
import { detourOfMatches, detourReturnOfMatches } from "../shell/detour/detourRoutes";
import { appPaths } from "../shared/routing/appPaths";
import { TAB_ROUTES } from "./appRoutes";

/** Which pages leave by the one Back (F87, W-11): sub-pages of the work do, the work itself doesn't. A place is matched as its project's router does, without its project. */
const ALL_TAB_ROUTES = [...TAB_ROUTES.inProject, ...TAB_ROUTES.outside];
const returnOf = (path: string) =>
  detourReturnOfMatches(
    (matchRoutes(ALL_TAB_ROUTES, path) ?? []).map(({ route, params }) => ({ handle: route.handle as unknown, params })),
  );
const isDetour = (path: string) =>
  detourOfMatches(
    (matchRoutes(ALL_TAB_ROUTES, path) ?? []).map(({ route }) => ({ handle: route.handle as unknown })),
  ) !== null;

it("marks the Data model's result and authoring as detours, and not the work they came from", () => {
  expect(isDetour(appPaths.extraction("fictional-thread", 3))).toBe(true);
  expect(isDetour("/workflows/new/step")).toBe(true);
  expect(isDetour("/items/fictional-item@a1/edit")).toBe(true);
  // Project settings too (W-11b): the one Back leaves it, back to where it was opened.
  expect(isDetour(appPaths.projectSettings())).toBe(true);
  // An import proposal and a batch's assembled vita too (W-11c).
  expect(isDetour(appPaths.importProposal("fictional-change-set"))).toBe(true);
  expect(isDetour(appPaths.batchVita("fictional-batch", "fictional-vita"))).toBe(true);
  // "Report a problem", opened beside the page (W-11d).
  expect(isDetour("/report-a-problem")).toBe(true);
  // A vita opened first returns to its batch, which its own link used to name (Sol W-11c S1).
  expect(returnOf(appPaths.batchVita("fictional-batch", "fictional-vita"))).toBe(appPaths.batch("fictional-batch"));
  // Imports live with the documents now; /threads would open a new Thread's draft (F108, Sol r3 B-S1).
  expect(returnOf(appPaths.importProposal("fictional-import"))).toBe(appPaths.sources());
  expect(isDetour(appPaths.ontology())).toBe(false);
  expect(isDetour(appPaths.workflows())).toBe(false);
});

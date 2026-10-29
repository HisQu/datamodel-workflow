import { matchRoutes } from "react-router";
import { expect, it } from "vitest";
import { detourOfMatches } from "../shell/detour/detourRoutes";
import { appPaths } from "../shared/routing/appPaths";
import { TAB_ROUTES } from "./appRoutes";

/** Which pages leave by the one Back (F87, W-11): sub-pages of the work do, the work itself doesn't. */
const isDetour = (path: string) => detourOfMatches((matchRoutes(TAB_ROUTES, path) ?? []).map(({ route }) => ({ handle: route.handle as unknown }))) !== null;

it("marks the Data model's result and authoring as detours, and not the work they came from", () => {
  expect(isDetour(appPaths.extraction("fictional-thread", 3))).toBe(true);
  expect(isDetour("/workflows/new/step")).toBe(true);
  expect(isDetour("/items/fictional-item@a1/edit")).toBe(true);
  // Project settings too (W-11b): the one Back leaves it, back to where it was opened.
  expect(isDetour(appPaths.projectSettings("fictional-project"))).toBe(true);
  // An import proposal and a batch's assembled vita too (W-11c).
  expect(isDetour(appPaths.importProposal("fictional-change-set"))).toBe(true);
  expect(isDetour(appPaths.batchVita("fictional-batch", "fictional-vita"))).toBe(true);
  expect(isDetour(appPaths.ontology())).toBe(false);
  expect(isDetour(appPaths.workflows())).toBe(false);
});

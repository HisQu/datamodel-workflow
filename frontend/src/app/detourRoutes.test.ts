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
  expect(isDetour(appPaths.ontology())).toBe(false);
  expect(isDetour(appPaths.workflows())).toBe(false);
});

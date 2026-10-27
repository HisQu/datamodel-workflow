import { matchRoutes } from "react-router";
import { describe, expect, it } from "vitest";
import { ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import { dataModelTabOfPath, dataModelTabPath, namesOneResource } from "./dataModelTabs";

const COMMIT = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad";

describe("the Data model page's tabs (F11)", () => {
  it("are told apart by their path, Model being the page's own address and a version below it", () => {
    expect(dataModelTabOfPath("/data-model")).toBe("model");
    expect(dataModelTabOfPath(`/data-model/${COMMIT}/terms/t`)).toBe("model");
    expect(dataModelTabOfPath("/data-model/instances/thread/9")).toBe("instances");
    expect(dataModelTabOfPath(`/data-model/checks/${COMMIT}`)).toBe("checks");
    expect(dataModelTabOfPath("/data-model/releases/d1")).toBe("releases");
  });

  it("route a fixed tab segment to its tab, never to a model version of that name", () => {
    const routes = [
      ROUTE_PATTERNS.ontologyVersion,
      ROUTE_PATTERNS.ontologyTerm,
      ROUTE_PATTERNS.instances,
      ROUTE_PATTERNS.ontologyChecks,
      ROUTE_PATTERNS.releases,
    ].map((path) => ({ path }));
    const matched = (pathname: string) => matchRoutes(routes, pathname)?.at(-1)?.route.path;
    expect(matched("/data-model/instances")).toBe(ROUTE_PATTERNS.instances);
    expect(matched("/data-model/checks")).toBe(ROUTE_PATTERNS.ontologyChecks);
    expect(matched("/data-model/releases")).toBe(ROUTE_PATTERNS.releases);
    expect(matched(`/data-model/${COMMIT}`)).toBe(ROUTE_PATTERNS.ontologyVersion);
  });

  it("let one result or one release show without a chosen project, but not a project-wide list", () => {
    expect(namesOneResource("/data-model/instances/thread/9")).toBe(true);
    expect(namesOneResource("/data-model/releases/d1")).toBe(true);
    expect(namesOneResource("/data-model/instances")).toBe(false);
    expect(namesOneResource("/data-model/releases")).toBe(false);
  });

  it("keep the chosen model version between Model and Checks", () => {
    expect(dataModelTabPath("checks", COMMIT)).toBe(`/data-model/checks/${COMMIT}`);
    expect(dataModelTabPath("model", COMMIT)).toBe(`/data-model/${COMMIT}`);
    expect(dataModelTabPath("model", null)).toBe("/data-model");
  });
});

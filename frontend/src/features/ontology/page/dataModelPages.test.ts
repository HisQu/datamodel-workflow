import { matchRoutes } from "react-router";
import { describe, expect, it } from "vitest";
import { ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import { dataModelPageOfPath, namesOneResource, versionedPagePath } from "./dataModelPages";

const COMMIT = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad";

describe("the Data model page's pages (F77: one navigation level)", () => {
  it("are told apart by their path, the terms being the page's own address and a version below it", () => {
    expect(dataModelPageOfPath("/data-model")).toBe("terms");
    expect(dataModelPageOfPath(`/data-model/${COMMIT}/terms/t`)).toBe("terms");
    expect(dataModelPageOfPath("/data-model/instances/thread/9")).toBe("result");
    expect(dataModelPageOfPath("/data-model/releases/d1")).toBe("release");
  });

  it("route a fixed segment to its page, never to a model version of that name", () => {
    const routes = [
      ROUTE_PATTERNS.ontologyVersion,
      ROUTE_PATTERNS.ontologyTerm,
      ROUTE_PATTERNS.instances,
      ROUTE_PATTERNS.formerChecks,
      ROUTE_PATTERNS.legacyRegests,
      ROUTE_PATTERNS.formerReleases,
      ROUTE_PATTERNS.release,
    ].map((path) => ({ path }));
    const matched = (pathname: string) => matchRoutes(routes, pathname)?.at(-1)?.route.path;
    expect(matched("/data-model/instances")).toBe(ROUTE_PATTERNS.instances);
    // The pages that went keep their addresses, which open the Data model or Documents.
    expect(matched(`/data-model/checks/${COMMIT}`)).toBe(ROUTE_PATTERNS.formerChecks);
    expect(matched("/data-model/regests")).toBe(ROUTE_PATTERNS.legacyRegests);
    expect(matched("/data-model/releases")).toBe(ROUTE_PATTERNS.formerReleases);
    expect(matched("/data-model/releases/d1")).toBe(ROUTE_PATTERNS.release);
    expect(matched(`/data-model/${COMMIT}`)).toBe(ROUTE_PATTERNS.ontologyVersion);
  });

  it("let one result or one release show without a chosen project, but not a project-wide list", () => {
    expect(namesOneResource("/data-model/instances/thread/9")).toBe(true);
    expect(namesOneResource("/data-model/releases/d1")).toBe(true);
    expect(namesOneResource("/data-model/instances")).toBe(false);
    expect(namesOneResource("/data-model/releases")).toBe(false);
  });

  it("open the terms at the chosen model version, or the latest", () => {
    expect(versionedPagePath("terms", COMMIT)).toBe(`/data-model/${COMMIT}`);
    expect(versionedPagePath("terms", null)).toBe("/data-model");
  });
});

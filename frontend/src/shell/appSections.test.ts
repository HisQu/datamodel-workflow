import { expect, it } from "vitest";
import { sidebarSectionOfPath } from "./appSections";

// Spec: SB-19 and #275: one browse surface at a time. The Workflows landing page is the list of Workflows, so it has no
// sidebar beside it; a Workflow's own page keeps the sidebar to move between them, as the other sections do.
it("gives the Workflows landing page no sidebar, and its other pages theirs", () => {
  expect(sidebarSectionOfPath("/workflows")).toBeNull();
  expect(sidebarSectionOfPath("/workflows/fictional-workflow@1")).toBe("workflows");
  expect(sidebarSectionOfPath("/threads")).toBe("threads");
  expect(sidebarSectionOfPath("/data-model")).toBeNull();
});

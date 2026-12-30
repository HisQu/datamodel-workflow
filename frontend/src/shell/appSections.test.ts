import { expect, it } from "vitest";
import { sectionOfPath, sidebarSectionOfPath } from "./appSections";

// Spec: SB-19 and #275: one browse surface at a time. The Workflows landing page is the list of Workflows, so it has no
// sidebar beside it; a Workflow's own page keeps the sidebar to move between them, as the other sections do.
it("gives the Workflows landing page no sidebar, and its other pages theirs", () => {
  expect(sidebarSectionOfPath("/workflows")).toBeNull();
  expect(sidebarSectionOfPath("/workflows/fictional-workflow@1")).toBe("workflows");
  expect(sidebarSectionOfPath("/threads")).toBe("threads");
  expect(sidebarSectionOfPath("/data-model")).toBeNull();
});

// Spec: `docs/components/workflows.md`, As built: batch runs. A batch stays in no section, which its tab's icon, label
// and project switch read; only its page, not its assembled document, has the Runs sidebar beside it.
it("gives a batch the Runs sidebar without making it a page of Runs, and its assembled document none", () => {
  expect([sidebarSectionOfPath("/batches/b-1"), sectionOfPath("/batches/b-1")]).toEqual(["threads", null]);
  expect(sidebarSectionOfPath("/batches/b-1/its-document/d-1")).toBeNull();
});

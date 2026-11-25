import { expect, it } from "vitest";
import { listedWorkflow } from "../list/workflowListFixtures";
import { takenName } from "./takenName";

// Spec: review of E3 (P2-1, P2-2) and workflow-names WN-4: module B saves a created Workflow whose name another of the
// project's own holds as that one's next version, so a new Workflow or a library Workflow's copy names the clash
// instead of replacing it unseen. A library's name, the project's own edit and the copy's own name are free.
const OFFERED = [listedWorkflow("letters", { name: "Sort the letters" }), listedWorkflow("library-ingest", { name: "Ingest text documents", library: "dmw" })];

it("names the project's own Workflow a new one or a copy would continue", () => {
  expect(takenName(OFFERED, "  sort THE letters ", { itemId: "new-1", base: null })).toBe("Sort the letters");
  expect(takenName(OFFERED, "Sort the letters", { itemId: "library-x", base: "library-x@1", derivation: { itemId: "copy-1", within: null, chosen: false } })).toBe("Sort the letters");
});

it("leaves a free name, a library's name, the project's own edit and the copy's own name alone", () => {
  expect(takenName(OFFERED, "Read the registers", { itemId: "new-1", base: null })).toBeNull();
  expect(takenName(OFFERED, "Ingest text documents", { itemId: "new-1", base: null })).toBeNull();
  expect(takenName(OFFERED, "Sort the letters", { itemId: "other", base: "other@1", derivation: null })).toBeNull();
  expect(takenName(OFFERED, "Sort the letters", { itemId: "library-x", base: "library-x@1", derivation: { itemId: "letters", within: null, chosen: false } })).toBeNull();
});

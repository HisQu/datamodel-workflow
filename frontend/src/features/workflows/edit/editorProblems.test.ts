import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { decodeWorkflowContent, type WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { readObject } from "../../../api/http/jsonDecoding";
import { editorProblems } from "./editorProblems";

const DRAFT: WorkflowContent = {
  kind: "workflow",
  name: "Fictional review",
  description: "",
  structure: { kind: "sequence" },
  steps: [
    { key: "gather", role: "main", step: "gather@1", start: "automatic", input_bindings: {} },
    { key: "decide", role: "main", step: "decide@1", start: "automatic", input_bindings: { links: { from_step: "gather", part: "answer" } } },
  ],
  exports: {},
  derived_from: null,
};

const SHIPPED = new URL("../../../../../server/seed/library/items/workflows/", import.meta.url);

describe("editorProblems", () => {
  it("puts the server's problems on the step their path names", () => {
    const problems = editorProblems(DRAFT, [
      { path: "content.steps.0.step", message: "The step version does not exist.", check: null, limit: null },
      { path: "content.steps.1.input_bindings", message: "Required input 'note' is not bound.", check: null, limit: null },
      { path: "content.exports", message: "Something about exports.", check: null, limit: null },
    ]);
    // Whether `note` is filled is the server's to say: it alone reads defaults (WD-1+3 D-7).
    expect(Object.fromEntries(problems.byKey)).toEqual({
      gather: ["The step version does not exist."],
      decide: ["Required input 'note' is not bound."],
    });
    expect(problems.general).toEqual(["Something about exports."]);
    expect(problems.count).toBe(3);
  });

  it("counts a problem with the Workflow's own name or description once: its field shows it (WD-1+3 taste round)", () => {
    const problems = editorProblems(DRAFT, [
      { path: "content.workflow.name", message: "Field required", check: "missing", limit: null },
      { path: "content.workflow.translations.de.description", message: "Field required", check: "missing", limit: null },
    ]);
    expect(problems.general).toEqual([]);
    expect(problems.count).toBe(2);
  });

  // Spec: F102 CP-04: what a binding may name is module B's to say, the fork point included, so a
  // shipped Workflow B's check accepts (the server's seed checks) shows no problem in the editor.
  it.each(readdirSync(SHIPPED))("shows no problem in the shipped Workflow %s", (file) => {
    const shipped = decodeWorkflowContent(readObject(JSON.parse(readFileSync(new URL(file, SHIPPED), "utf8")), file));
    expect(editorProblems(shipped, []).count).toBe(0);
  });
});

import { describe, expect, it } from "vitest";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { editorProblems } from "./editorProblems";

const DRAFT: WorkflowContent = {
  kind: "workflow",
  name: "Fictional review",
  description: "",
  structure: { kind: "sequence" },
  steps: [
    { key: "decide", role: "main", step: "decide@1", start: "automatic", input_bindings: { links: { from_step: "gather", part: "answer" } } },
    { key: "gather", role: "main", step: "gather@1", start: "automatic", input_bindings: {} },
  ],
  exports: {},
  derived_from: null,
};

const DESCRIBE = { forward: (slot: string) => `forward ${slot}` };

describe("editorProblems", () => {
  it("puts the server's problems on the step their path names, and the editor's own beside them", () => {
    const problems = editorProblems(
      DRAFT,
      [
        { path: "content.steps.1.step", message: "The step version does not exist.", check: null, limit: null },
        { path: "content.steps.0.input_bindings", message: "Required input 'note' is not bound.", check: null, limit: null },
        { path: "content.exports", message: "Something about exports.", check: null, limit: null },
      ],
      DESCRIBE,
    );
    // Whether `note` is filled is the server's to say: it alone reads defaults (WD-1+3 D-7).
    expect(Object.fromEntries(problems.byKey)).toEqual({
      gather: ["The step version does not exist."],
      decide: ["Required input 'note' is not bound.", "forward links"],
    });
    expect(problems.general).toEqual(["Something about exports."]);
    expect(problems.count).toBe(4);
  });

  it("counts a problem with the Workflow's own name or description once: its field shows it (WD-1+3 taste round)", () => {
    const problems = editorProblems(
      DRAFT,
      [
        { path: "content.workflow.name", message: "Field required", check: "missing", limit: null },
        { path: "content.workflow.translations.de.description", message: "Field required", check: "missing", limit: null },
      ],
      DESCRIBE,
    );
    expect(problems.general).toEqual([]);
    // The two at the texts, and the fixture's forward binding.
    expect(problems.count).toBe(3);
  });
});

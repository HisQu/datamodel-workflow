import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { decodeWorkflowContent, type WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { readObject } from "../../../api/http/jsonDecoding";
import { editorProblems } from "./editorProblems";

/** B's sentence as it came: the wording is `definitionProblemText`'s, tested there. */
const AS_SENT = (problem: { readonly message: string }) => problem.message;

const DRAFT: WorkflowContent = {
  kind: "workflow",
  name: "Fictional review",
  description: "",
  structure: { kind: "sequence" },
  steps: [
    { key: "gather", role: "main", step: "gather@1", start: "automatic", input_bindings: {} },
    {
      key: "decide",
      role: "main",
      step: "decide@1",
      start: "automatic",
      input_bindings: { links: { from_step: "gather", part: "answer" } },
    },
  ],
  exports: {},
  derived_from: null,
};

const SHIPPED = new URL("../../../../../server/seed/library/items/workflows/", import.meta.url);

function shipped(file: string): WorkflowContent {
  return decodeWorkflowContent(readObject(JSON.parse(readFileSync(new URL(file, SHIPPED), "utf8")), file));
}

describe("editorProblems", () => {
  it("puts the server's problems on the step their path names", () => {
    const problems = editorProblems(
      DRAFT,
      [
        {
          path: "content.steps.0.step",
          message: "The step version does not exist.",
          check: null,
          limit: null,
          rule: null,
        },
        {
          path: "content.steps.1.input_bindings",
          message: "Required input 'note' is not bound.",
          check: null,
          limit: null,
          rule: null,
        },
        { path: "content.exports", message: "Something about exports.", check: null, limit: null, rule: null },
      ],
      AS_SENT,
    );
    // Whether `note` is filled is the server's to say: it alone reads defaults (WD-1+3 D-7).
    expect(Object.fromEntries(problems.byKey)).toEqual({
      gather: ["The step version does not exist."],
      decide: ["Required input 'note' is not bound."],
    });
    expect(problems.general.map((problem) => problem.message)).toEqual(["Something about exports."]);
    expect(problems.count).toBe(3);
  });

  it("counts a problem with the Workflow's own name or description once: its field shows it (WD-1+3 taste round)", () => {
    const problems = editorProblems(
      DRAFT,
      [
        { path: "content.workflow.name", message: "Field required", check: "missing", limit: null, rule: null },
        {
          path: "content.workflow.translations.de.description",
          message: "Field required",
          check: "missing",
          limit: null,
          rule: null,
        },
      ],
      AS_SENT,
    );
    expect(problems.general).toEqual([]);
    expect(problems.count).toBe(2);
  });

  // Spec: F102 CP-04: what a binding may name is module B's to say, the fork point included, so a
  // shipped Workflow B's check accepts (the server's seed checks) shows no problem in the editor,
  // on its cards or in the inspector's inputs.
  it.each(readdirSync(SHIPPED))("shows no problem in the shipped Workflow %s", (file) => {
    const problems = editorProblems(shipped(file), [], AS_SENT);
    expect([problems.count, problems.refusedBindings.size]).toEqual([0, 0]);
  });

  // Spec: AU-6 ("validation marks nodes with problems"): B places a binding to a step that is not
  // earlier at that binding, the path its check sends once `accept` moves before `correct`
  // (test_served_ports_routes.py), so the moved step's card and that input are marked.
  it("marks the step and input a move made bind forward, where B places the problem", () => {
    const opened = shipped("correct-knowledge-data.json");
    const message = "step 'accept' binds input 'result' to 'correct', which is not an earlier step";
    const moved = { ...opened, steps: [...opened.steps].reverse() };
    const problems = editorProblems(
      moved,
      [{ path: "content.workflow.steps.0.input_bindings.result", message, check: null, limit: null, rule: null }],
      AS_SENT,
    );
    expect([Object.fromEntries(problems.byKey), [...problems.refusedBindings]]).toEqual([
      { accept: [message] },
      ["accept.result"],
    ]);
  });
});

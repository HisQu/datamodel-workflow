import { describe, expect, it } from "vitest";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { PortCatalogue, StepPorts } from "../model/workflowPorts";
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

const PORTS: PortCatalogue = new Map<string, StepPorts>([
  ["decide@1", { inputs: { links: { accepts: ["text"], required: true }, note: { accepts: ["text"], required: true } }, outputs: { comment: ["text"] } }],
  ["gather@1", { inputs: {}, outputs: { answer: ["text"] } }],
]);

const DESCRIBE = { forward: (slot: string) => `forward ${slot}`, unbound: (slot: string) => `unbound ${slot}` };

describe("editorProblems", () => {
  it("puts the server's problems on the step their path names, and the editor's own beside them", () => {
    const problems = editorProblems(
      DRAFT,
      PORTS,
      [
        { path: "content.steps.1.step", message: "The step version does not exist.", check: null, limit: null },
        { path: "content.exports", message: "Something about exports.", check: null, limit: null },
      ],
      DESCRIBE,
    );
    expect(Object.fromEntries(problems.byKey)).toEqual({
      gather: ["The step version does not exist."],
      decide: ["forward links", "unbound note"],
    });
    expect(problems.general).toEqual(["Something about exports."]);
    expect(problems.count).toBe(4);
  });
});

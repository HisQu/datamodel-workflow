import { describe, expect, it } from "vitest";
import { definitionPath, problemsAt } from "./useDefinitionCheck";

const problem = (path: string) => ({ path, message: "fictional", check: null, limit: null, rule: null });

describe("definitionPath", () => {
  it("reads the server's paths with and without union tags as paths into the definition", () => {
    expect(definitionPath(problem("content.step.definition.agent.prompt"))).toBe("prompt");
    expect(definitionPath(problem("content.definition.placeholders.labels"))).toBe("placeholders.labels");
    expect(definitionPath(problem("content.step.definition.tool.tool"))).toBe("tool");
    expect(definitionPath(problem("definition.tool"))).toBe("tool");
    expect(definitionPath(problem("content.workflow.steps.2.input_bindings"))).toBe("steps.2.input_bindings");
    expect(definitionPath(problem("content.steps.1.step"))).toBe("steps.1.step");
    expect(definitionPath(problem("content.artifact.content"))).toBe("content");
  });

  it("gives a field its own problems and those inside it", () => {
    const problems = [
      problem("content.step.definition.tool.inputs.glossary.selector"),
      problem("content.step.definition.tool.inputs_extra"),
    ];
    expect(problemsAt(problems, "inputs").map((found) => found.path)).toEqual([
      "content.step.definition.tool.inputs.glossary.selector",
    ]);
  });
});

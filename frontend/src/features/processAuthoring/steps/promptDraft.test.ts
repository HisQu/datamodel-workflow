import { describe, expect, it, vi } from "vitest";
import { newPromptEdit, promptAt, promptDraftOf, stepAsWritten } from "./promptDraft";
import { newStepDefinition } from "./stepDefinitions";

// Spec: reviews.md R-3, B6. An empty description is no description: the server's shapes say
// what that means for the merge, instead of a refused save.
describe("newPromptEdit", () => {
  const draft = {
    kind: "new",
    itemId: "01a18800-0000-7000-8000-000000000001",
    name: "Fictional prompt",
    text: "Read {document}.",
  } as const;

  it("leaves an empty description out and keeps a written one", () => {
    expect(newPromptEdit({ ...draft, description: "" }, "fallback")).toEqual({
      operation: "create",
      intent: "new",
      item_id: draft.itemId,
      content: { kind: "prompt", name: "Fictional prompt", text: "Read {document}." },
    });
    expect(newPromptEdit({ ...draft, description: "Reads one fictional document." }, "fallback")).toMatchObject({
      content: { description: "Reads one fictional document." },
    });
  });
});

// Spec: AU-4: a step pins its new prompt's version; saved again once both are merged, the one `main` (`null`) holds.
vi.mock("../../../api/content/changeSetsApi", () => ({
  itemReferenceAt: (_project: string, head: string | null, itemId: string) => `${itemId}@${head ?? "main"}`,
}));
it("pins a new prompt's version on the change set or main, and a chosen one as chosen", async () => {
  const prompt = { kind: "new", itemId: "new", name: "", description: "", text: "" } as const;
  expect(await promptAt("project", "head", prompt, "chosen@a")).toBe("new@head");
  expect(await promptAt("project", null, prompt, null)).toBe("new@main");
  expect(await promptAt("project", null, promptDraftOf("chosen@a"), "chosen@a")).toBe("chosen@a");
});

// Spec: "Ask the agent" carries what the person is editing now, unsaved edits included (the 25 Nov brief; Sol R1 S3):
// a stored agent step's task written in the form, not yet saved as a prompt, is part of the step the agent is asked about.
describe("stepAsWritten", () => {
  const step = { ...newStepDefinition("agent", "Annotate"), prompt: "prompt-1@a" };
  const names = { prompt: "Annotate", instructions: "Annotate: instructions" };

  it("puts a prompt written in the form in the step, where its version will be pinned", () => {
    const written = {
      kind: "new",
      itemId: "01a18800-0000-7000-8000-000000000002",
      name: "",
      description: "",
      text: "Mark every fictional place.",
    } as const;
    expect(stepAsWritten(step, written, null, names)).toMatchObject({
      kind: "step",
      definition: { prompt: { kind: "prompt", name: "Annotate", text: "Mark every fictional place." } },
    });
  });

  it("keeps a chosen prompt's version", () => {
    expect(stepAsWritten(step, promptDraftOf("prompt-1@a"), null, names)).toMatchObject({
      definition: { prompt: "prompt-1@a" },
    });
  });
});

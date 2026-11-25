import { describe, expect, it } from "vitest";
import { newPromptEdit } from "./promptDraft";

// Spec: reviews.md R-3, B6. An empty description is no description: the server's shapes say
// what that means for the merge, instead of a refused save.
describe("newPromptEdit", () => {
  const draft = { kind: "new", itemId: "01a18800-0000-7000-8000-000000000001", name: "Fictional prompt", text: "Read {document}." } as const;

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

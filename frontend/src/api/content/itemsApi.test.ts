import { expect, it, vi } from "vitest";
import { getItemVersion } from "./itemsApi";

const served = vi.hoisted((): { body: unknown } => ({ body: null }));
vi.mock("../http/httpClient", () => ({
  requestJson: (request: { decodeResponse: (body: unknown) => unknown }) =>
    Promise.resolve(request.decodeResponse(served.body)),
  withQuery: (path: string) => path,
}));

// Spec: the orchestrator's UI wording brief, item 2 (acceptance-runs shot c-03b-new-prompt.png): a replaced
// prompt's page showed its stored JSON. A prompt's text and a skill's instructions are Markdown
// (prompts.py PromptContent.text, skills.py SkillContent.body) and read as text; other items keep their stored text.
it("reads a prompt's text and a skill's instructions as the Markdown the item page shows", async () => {
  served.body = {
    reference: "fictional-prompt@1",
    kind: "prompt",
    name: "Annotate",
    definition: {
      kind: "prompt",
      name: "Annotate",
      description: "Annotates one entry.",
      text: "Annotate **the entry**.",
    },
  };
  expect(await getItemVersion("fictional-prompt@1")).toMatchObject({ markdown: "Annotate **the entry**." });

  served.body = {
    reference: "fictional-skill@1",
    kind: "skill",
    name: "lookup",
    definition: { kind: "skill", name: "lookup", description: "Looks terms up.", files: [], body: "# Look terms up" },
  };
  expect(await getItemVersion("fictional-skill@1")).toMatchObject({ markdown: "# Look terms up" });

  served.body = {
    reference: "fictional-module@1",
    kind: "ontology_module",
    name: "Core",
    rdf: { turtle: "@prefix ex: <http://example.invalid/> ." },
  };
  expect(await getItemVersion("fictional-module@1")).toMatchObject({ markdown: null, textIsTurtle: true });
});

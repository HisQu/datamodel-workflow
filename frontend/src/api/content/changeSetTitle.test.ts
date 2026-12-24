import fs from "node:fs";
import path from "node:path";
import { afterEach, expect, it, vi } from "vitest";
import { CHANGE_SET_TITLE_MAX_LENGTH, proposeItemEdits } from "./changeSetsApi";

const SCHEMA = path.resolve(import.meta.dirname, "..", "..", "..", "..", "schema", "openapi.json");

afterEach(() => {
  vi.unstubAllGlobals();
});

// Spec: content.md D-17 (`ChangeSetProposalBody`): a title over the server's limit is refused. A form's own title names
// the item, and a question of 200 characters is valid (D-10), so its title is sent cut, counted as the server counts.
it("sends a change set's title within the server's limit", async () => {
  const schema = JSON.parse(fs.readFileSync(SCHEMA, "utf8")) as {
    components: { schemas: Record<string, { properties: { title: { maxLength: number } } }> };
  };
  const proposal = schema.components.schemas["ChangeSetProposalBody"];
  expect(proposal?.properties.title.maxLength).toBe(CHANGE_SET_TITLE_MAX_LENGTH);
  const fetch = vi.fn((_url: string, _request: { body: string }) =>
    Promise.resolve(new Response(JSON.stringify({ outcome: "nothing_to_change" }), { status: 200 })),
  );
  vi.stubGlobal("fetch", fetch);
  await proposeItemEdits("project", `Change question: ${"𝔇".repeat(CHANGE_SET_TITLE_MAX_LENGTH)}`, []);
  const sent = JSON.parse(fetch.mock.calls[0]?.[1].body ?? "") as { title: string };
  expect(sent.title).toBe(`Change question: ${"𝔇".repeat(CHANGE_SET_TITLE_MAX_LENGTH - 17)}`);
});

import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { callBoxTool } from "../../src/routes/apiKey/boxTools.js";
import { testBox } from "../support/fixtures.js";

// Spec: threads.md T-3c. On an API-key route the connector gives the LLM file tools on the Run's box: list, read by
// line, search, write and replace, with paths relative to the box; nothing outside it, nothing in its read-only
// folders. A wrong argument is an error the LLM can correct. Fictional content only.

describe("an API-key route's box tools", () => {
  it("writes a file in parts, reads it by line, corrects one line and finds it", async () => {
    const box = testBox();
    const file = "output/step-extract/instance-data.jsonl";
    expect(await callBoxTool(box, "box_write", { path: file, mode: "replace_all", text: '{"turtle": "entity:ortwin a ex:Person ."}' })).toEqual({ text: "Written.", isError: false });
    await callBoxTool(box, "box_write", { path: file, mode: "append", text: '{"turtle": "entity:imma a ex:Persn ."}\n' });
    expect((await callBoxTool(box, "box_read", { path: file, from_line: 2 })).text).toBe('2: {"turtle": "entity:imma a ex:Persn ."}');
    expect(await callBoxTool(box, "box_replace", { path: file, old_text: "ex:Persn", new_text: "ex:Person" })).toEqual({ text: "Replaced.", isError: false });
    expect(fs.readFileSync(path.join(box.folder, file), "utf8").split("\n").filter(Boolean)).toHaveLength(2);
    expect((await callBoxTool(box, "box_search", { text: "IMMA" })).text).toBe(`${file}:2: {"turtle": "entity:imma a ex:Person ."}`);
    expect((await callBoxTool(box, "box_list", {})).text).toContain(file);
  });

  it("refuses paths outside the box and writes into its read-only folders, as errors the LLM can correct", async () => {
    const box = testBox();
    fs.mkdirSync(path.join(box.folder, "inputs"), { recursive: true });
    fs.writeFileSync(path.join(box.folder, "inputs", "step-prompt.md"), "Ortwin Fabelmann");
    expect(await callBoxTool(box, "box_read", { path: "../elsewhere.txt" })).toMatchObject({ isError: true });
    expect(await callBoxTool(box, "box_write", { path: "inputs/step-prompt.md", mode: "replace_all", text: "x" })).toMatchObject({ isError: true });
    expect((await callBoxTool(box, "box_read", { path: "inputs/step-prompt.md" })).text).toBe("1: Ortwin Fabelmann");
    expect(await callBoxTool(box, "box_replace", { path: "work/none.md", old_text: "a", new_text: "b" })).toMatchObject({ isError: true });
    expect(await callBoxTool(box, "box_write", { path: "work/x.md", mode: "sideways", text: "x" })).toMatchObject({ isError: true });
  });

  // Security review M-8, by the same rule as the agents' own file tools: a later agent session in the box would load it.
  it("writes nothing into the agents' configuration in the box", async () => {
    const box = testBox();
    for (const file of [".claude/settings.json", ".agents/skills/planted/SKILL.md", ".codex/config.toml", ".mcp.json"]) {
      expect(await callBoxTool(box, "box_write", { path: file, mode: "replace_all", text: "{}" })).toMatchObject({ isError: true });
      expect(fs.existsSync(path.join(box.folder, file))).toBe(false);
    }
  });
});

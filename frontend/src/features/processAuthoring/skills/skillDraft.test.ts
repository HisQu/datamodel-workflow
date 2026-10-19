import { describe, expect, it } from "vitest";
import { bundledFileRow, NEW_SKILL, skillContent, skillDraftProblems, type SkillDraft } from "./skillDraft";

const TOOL = { kind: "tool", itemId: "01a154bc-e163-715a-b054-d92f592b47df", name: "find_candidate_passages", reference: "01a154bc-e163-715a-b054-d92f592b47df@d107fd8d979447869e5eda801c603ad1a743f47b" } as const;
const GLOSSARY = { kind: "artifact", itemId: "01a15428-d255-768d-89f7-aa109b9ce426", name: "Fabelwerk Glossar Immaterielle Werte", reference: "01a15428-d255-768d-89f7-aa109b9ce426@1e011be680f07242752d3df8be689ca25bfa5a2f" } as const;

const SKILL: SkillDraft = {
  name: "fictional-figures",
  description: "Check a fictional figure against its table row.",
  body: "# Fictional figures\n\nRead the row, then the header.",
  files: [bundledFileRow(TOOL), bundledFileRow(GLOSSARY)],
};

describe("a new skill from the form (processes.md P-4)", () => {
  it("becomes skill content with each bundled item where the agent finds it", () => {
    expect(skillContent(SKILL)).toEqual({
      kind: "skill",
      name: "fictional-figures",
      description: "Check a fictional figure against its table row.",
      body: "# Fictional figures\n\nRead the row, then the header.",
      files: [
        // An artifact floats with the Thread's content version; a tool is pinned.
        { path: "references/fabelwerk-glossar-immaterielle-werte.md", artifact: { item: GLOSSARY.itemId } },
        { path: "scripts/find_candidate_passages", tool: TOOL.reference },
      ],
    });
  });

  it("names what keeps an empty or broken draft from being saved", () => {
    expect(skillDraftProblems(NEW_SKILL)).toEqual(["name_missing", "description_missing", "body_missing"]);
    expect(skillDraftProblems(SKILL)).toEqual([]);
    expect(skillDraftProblems({ ...SKILL, name: "Fictional Figures" })).toEqual(["name_form"]);
    expect(skillDraftProblems({ ...SKILL, description: "two\nlines" })).toEqual(["description_one_line"]);
  });

  it("refuses file paths outside scripts/, references/ and assets/, and the same path twice", () => {
    const [tool, glossary] = SKILL.files;
    if (tool === undefined || glossary === undefined) throw new Error("fixture");
    expect(skillDraftProblems({ ...SKILL, files: [{ ...tool, path: "../outside.mjs" }, glossary] })).toEqual(["file_path"]);
    expect(skillDraftProblems({ ...SKILL, files: [tool, { ...glossary, path: tool.path }] })).toEqual(["file_duplicate"]);
  });
});

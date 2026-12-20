import { describe, expect, it } from "vitest";
import { editFormFits } from "../itemEditForms";
import {
  bundledFileRow,
  NEW_SKILL,
  skillContent,
  skillDraftOf,
  skillDraftProblems,
  type SkillContent,
  type SkillDraft,
} from "./skillDraft";

const TOOL = {
  kind: "tool",
  itemId: "01a154bc-e163-715a-b054-d92f592b47df",
  name: "find_candidate_passages",
  reference: "01a154bc-e163-715a-b054-d92f592b47df@d107fd8d979447869e5eda801c603ad1a743f47b",
} as const;
const GLOSSARY = {
  kind: "artifact",
  itemId: "01a15428-d255-768d-89f7-aa109b9ce426",
  name: "Fabelwerk Glossar",
  reference: "01a15428-d255-768d-89f7-aa109b9ce426@1e011be680f07242752d3df8be689ca25bfa5a2f",
} as const;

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
        { path: "references/fabelwerk-glossar.md", artifact: { item: GLOSSARY.itemId } },
        { path: "scripts/find_candidate_passages", tool: TOOL.reference },
      ],
    });
  });

  it("names what the form still lacks: a name, a description, the instructions, an item for each file", () => {
    expect(skillDraftProblems(NEW_SKILL)).toEqual(["name_missing", "description_missing", "body_missing"]);
    expect(skillDraftProblems(SKILL)).toEqual([]);
    const [tool, glossary] = SKILL.files;
    if (tool === undefined || glossary === undefined) throw new Error("fixture");
    expect(skillDraftProblems({ ...SKILL, files: [tool, { ...glossary, item: "" }] })).toEqual(["file_item"]);
  });

  it("leaves whether the skill is valid to the server's check, as saving it does (T5-07)", () => {
    const [tool, glossary] = SKILL.files;
    if (tool === undefined || glossary === undefined) throw new Error("fixture");
    // The name's form, a description that would end the file's header comment, a path outside
    // scripts/, references/ or assets/, the same path twice: module B says why, not the form.
    expect(skillDraftProblems({ ...SKILL, name: "Fictional Figures", description: "ends the header -->" })).toEqual([]);
    expect(
      skillDraftProblems({
        ...SKILL,
        files: [
          { ...tool, path: "../outside.mjs" },
          { ...glossary, path: "../outside.mjs" },
        ],
      }),
    ).toEqual([]);
  });
});

// Spec: threads.md T-3c, editor gaps (PRV-122): a user changes an existing skill's body
// and files by hand. The form starts from the stored skill and saves it back unchanged until edited; a skill bundling a
// pinned or role-chosen artifact, which the form can't show, is changed with the agent.
describe("an existing skill in the form", () => {
  const stored = {
    kind: "skill",
    name: "fictional-register",
    description: "Read an invented register entry.",
    body: "Quote Petri Hasenbein exactly.\n",
    files: [
      { path: "references/terms.md", artifact: { item: "0192f0d0-6666-7000-8000-000000000001" } },
      { path: "scripts/count", tool: "0192f0d0-7777-7000-8000-000000000001@abc" },
    ],
  } satisfies SkillContent;

  it("starts from the stored skill and gives it back as it was", () => {
    const draft = skillDraftOf(stored);
    expect(draft?.files.map((file) => file.source)).toEqual(["artifact", "tool"]);
    expect(draft === null ? null : skillContent(draft)).toEqual(stored);
  });

  it("leaves a skill with a pinned artifact to the agent, so its edit by hand offers the agent instead of an empty form", () => {
    const pinned = {
      ...stored,
      files: [{ path: "references/x.md", artifact: { version: "0192f0d0-6666-7000-8000-000000000001@def" } }],
    };
    expect(skillDraftOf(pinned)).toBeNull();
    expect(editFormFits({ kind: "skill", definition: pinned })).toBe(false);
    expect(editFormFits({ kind: "skill", definition: stored })).toBe(true);
  });
});

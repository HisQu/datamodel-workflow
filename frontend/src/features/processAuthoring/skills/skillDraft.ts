import type { ApiSchema } from "../../../api/apiSchema";
import type { ListedProjectItem } from "../../../api/content/authoring/processAuthoringApi";

/**
 * A new skill as the form edits it (processes.md P-4, the Agent Skills format): a name the
 * agent sees, a one-line description that tells it when to use the skill, the SKILL.md
 * body, and files bundled from reviewed items. A bundled file is a tool version, pinned,
 * or an artifact read as of each Thread's content version; the skill never copies them.
 */

export type SkillContent = ApiSchema<"SkillContent">;
type BundledFile = SkillContent["files"][number];

export interface BundledFileRow {
  readonly path: string;
  readonly source: "tool" | "artifact";
  /** A tool's `VersionRef`, or an artifact's item ID. */
  readonly item: string;
}

export interface SkillDraft {
  readonly name: string;
  readonly description: string;
  readonly body: string;
  readonly files: readonly BundledFileRow[];
}

export const NEW_SKILL: SkillDraft = { name: "", description: "", body: "", files: [] };

/** The server's rules (`SkillContent`, `BundledTool.path`); checked here to say why early. */
export const SKILL_NAME_PATTERN = /^[a-z0-9]+(-[a-z0-9]+)*$/;
export const MAXIMUM_SKILL_NAME_LENGTH = 64;
export const MAXIMUM_DESCRIPTION_LENGTH = 1024;
export const MAXIMUM_BUNDLED_FILES = 50;
const BUNDLED_PATH_PATTERN = /^(scripts|references|assets)(\/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}){1,4}$/;

export type SkillDraftProblem = "name_missing" | "name_form" | "description_missing" | "description_one_line" | "body_missing" | "file_path" | "file_duplicate" | "file_item";

/** What keeps the draft from being a skill, in form order; empty when it is one. */
export function skillDraftProblems(draft: SkillDraft): readonly SkillDraftProblem[] {
  const problems: SkillDraftProblem[] = [];
  if (draft.name === "") problems.push("name_missing");
  else if (!SKILL_NAME_PATTERN.test(draft.name) || draft.name.length > MAXIMUM_SKILL_NAME_LENGTH) problems.push("name_form");
  if (draft.description.trim() === "") problems.push("description_missing");
  else if (/[\r\n]/.test(draft.description)) problems.push("description_one_line");
  if (draft.body.trim() === "") problems.push("body_missing");
  if (draft.files.some((file) => !BUNDLED_PATH_PATTERN.test(file.path))) problems.push("file_path");
  if (new Set(draft.files.map((file) => file.path)).size !== draft.files.length) problems.push("file_duplicate");
  if (draft.files.some((file) => file.item === "")) problems.push("file_item");
  return problems;
}

/** The item content a change set takes; files in path order, as the server stores them. */
export function skillContent(draft: SkillDraft): SkillContent {
  const files = [...draft.files]
    .sort((left, right) => left.path.localeCompare(right.path))
    .map((file): BundledFile => (file.source === "tool" ? { path: file.path, tool: file.item } : { path: file.path, artifact: { item: file.item } }));
  return { kind: "skill", name: draft.name, description: draft.description.trim(), body: draft.body, files };
}

/**
 * A new row for a bundled item, at a path the agent recognises: a tool under `scripts/`
 * with its name, an artifact under `references/`. The path stays editable.
 */
export function bundledFileRow(item: ListedProjectItem): BundledFileRow {
  if (item.kind === "tool") {
    return { path: `scripts/${fileStem(item.name)}`, source: "tool", item: item.reference };
  }
  return { path: `references/${fileStem(item.name)}.md`, source: "artifact", item: item.itemId };
}

/** A file name from an item's name: lowercase words joined by hyphens, as paths allow. */
function fileStem(name: string): string {
  const stem = name
    .normalize("NFKD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase()
    .replace(/[^a-z0-9_.]+/g, "-")
    .replace(/^[-.]+|-+$/g, "");
  return stem === "" ? "file" : stem.slice(0, 90);
}

import type { AuthoredItem } from "../../api/content/authoring/processAuthoringApi";
import { skillDraftOf } from "./skills/skillDraft";

/** The kinds `ItemEditForm` has a form for, with the text prefix of each. */
export const EDIT_FORMS = {
  step: { texts: "authoring.step" },
  label_list: { texts: "authoring.labelList" },
  artifact: { texts: "authoring.artifact" },
  capability_overrides: { texts: "authoring.capabilities" },
  tool: { texts: "authoring.tool" },
  skill: { texts: "authoring.skill" },
  competency_question: { texts: "authoring.question" },
} as const;

export type EditFormKind = keyof typeof EDIT_FORMS;

export function hasEditForm(kind: string | undefined): kind is EditFormKind {
  return kind !== undefined && kind in EDIT_FORMS;
}

/** The kinds `NewItemForm` has a form for: every form but a competency question's, which starts from a stored one. */
export type NewFormKind = Exclude<EditFormKind, "competency_question">;

export function hasNewForm(kind: string): kind is NewFormKind {
  return hasEditForm(kind) && kind !== "competency_question";
}

/** Whether this item's form can show what it holds: a skill bundling an artifact pinned or chosen by role can't, and is changed with the agent. */
export function editFormFits(content: AuthoredItem["content"]): boolean {
  if (content?.kind === "skill") return skillDraftOf(content.definition) !== null;
  return hasEditForm(content?.kind);
}

/** Whether an item of `kind` is changed by hand: in its form, or a Workflow in its graph editor; other kinds with the agent. */
export function hasHandEditor(kind: string): boolean {
  return kind === "workflow" || hasEditForm(kind);
}

/** Whether a new item of `kind` is made by hand (F37): in its form, or a Workflow in its graph editor. */
export function hasNewEditor(kind: string): boolean {
  return kind === "workflow" || hasNewForm(kind);
}

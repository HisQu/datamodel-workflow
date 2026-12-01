/** The kinds `ItemEditForm` has a form for, with the text prefix of each. */
export const EDIT_FORMS = {
  step: { texts: "authoring.step" },
  label_list: { texts: "authoring.labelList" },
  artifact: { texts: "authoring.artifact" },
  capability_overrides: { texts: "authoring.capabilities" },
  tool: { texts: "authoring.tool" },
  skill: { texts: "authoring.skill" },
} as const;

export type EditFormKind = keyof typeof EDIT_FORMS;

export function hasEditForm(kind: string | undefined): kind is EditFormKind {
  return kind !== undefined && kind in EDIT_FORMS;
}

/** Whether an item of `kind` is changed by hand: in its form, or a Workflow in its graph editor; other kinds with the agent. */
export function hasHandEditor(kind: string): boolean {
  return kind === "workflow" || hasEditForm(kind);
}

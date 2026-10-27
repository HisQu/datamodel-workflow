/** The kinds `ItemEditForm` has a form for, with the library tab and text prefix of each. */
export const EDIT_FORMS = {
  step: { tab: "steps", texts: "authoring.step" },
  label_list: { tab: "labelLists", texts: "authoring.labelList" },
  artifact: { tab: "artifacts", texts: "authoring.artifact" },
  capability_overrides: { tab: "capabilities", texts: "authoring.capabilities" },
} as const;

export type EditFormKind = keyof typeof EDIT_FORMS;

export function hasEditForm(kind: string | undefined): kind is EditFormKind {
  return kind !== undefined && kind in EDIT_FORMS;
}

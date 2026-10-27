import type { ItemKind } from "../../../api/content/reviewDecoders";
import { appPaths } from "../../../shared/routing/appPaths";

/**
 * What can be made new from the Workflows section (AU-7): a step, a skill, an artifact or
 * a label list in its form; a Workflow, a prompt or a tool with the agent, whose code and
 * text curators review as text. `authoring.library.new.<key>` names each.
 */
export const NEW_ITEMS = [
  { key: "workflows", kind: "workflow", form: null },
  { key: "steps", kind: "step", form: appPaths.newStep },
  { key: "prompts", kind: "prompt", form: null },
  { key: "tools", kind: "tool", form: null },
  { key: "skills", kind: "skill", form: appPaths.newSkill },
  { key: "artifacts", kind: "artifact", form: appPaths.newArtifact },
  { key: "labelLists", kind: "label_list", form: appPaths.newLabelList },
] as const satisfies readonly { readonly key: string; readonly kind: ItemKind; readonly form: (() => string) | null }[];

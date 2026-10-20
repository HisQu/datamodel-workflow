import type { ItemKind } from "../../../api/content/reviewDecoders";

/**
 * The library's tabs (authoring-ui.md AU-7): one per process item kind. The tab shown is
 * view state, `?tab=steps`; Workflows are the default.
 */
export type LibraryTab = "workflows" | "steps" | "prompts" | "tools" | "skills" | "artifacts" | "capabilities" | "labelLists";

export const LIBRARY_TABS: readonly LibraryTab[] = ["workflows", "steps", "prompts", "tools", "skills", "artifacts", "capabilities", "labelLists"];

export const LIBRARY_TAB_PARAMETER = "tab";

export const LIBRARY_TAB_KINDS: Readonly<Record<LibraryTab, ItemKind>> = {
  workflows: "workflow",
  steps: "step",
  prompts: "prompt",
  tools: "tool",
  skills: "skill",
  artifacts: "artifact",
  capabilities: "capability_overrides",
  labelLists: "label_list",
};

/** The tab a query parameter asks for; Workflows for anything else. */
export function libraryTabOf(parameter: string | null): LibraryTab {
  return LIBRARY_TABS.find((tab) => tab === parameter) ?? "workflows";
}

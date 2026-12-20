/**
 * The former library's tabs (authoring-ui.md AU-7). The library page is gone (F36): the
 * Workflows section lists Workflows only, and a Workflow's view reaches its steps and
 * resources. Kept only for `appPaths.workflows(tab)` and the authoring pages' breadcrumb,
 * outside this feature, until their owners drop them; `?tab=` no longer selects anything.
 */
export type LibraryTab =
  "workflows" | "steps" | "prompts" | "tools" | "skills" | "artifacts" | "capabilities" | "labelLists";

export const LIBRARY_TABS: readonly LibraryTab[] = [
  "workflows",
  "steps",
  "prompts",
  "tools",
  "skills",
  "artifacts",
  "capabilities",
  "labelLists",
];

export const LIBRARY_TAB_PARAMETER = "tab";

/** How a Workflow is shown: as a graph, or as nested lists. View state: `?display=list`. */
export type ProcessDisplay = "graph" | "list";

export const PROCESS_DISPLAYS: readonly ProcessDisplay[] = ["graph", "list"];

export const PROCESS_DISPLAY_PARAMETER = "display";

/** Edit mode of the Workflow page (authoring-ui.md AU-6): `?mode=edit`. View state too. */
export const PROCESS_MODE_PARAMETER = "mode";
export const EDIT_MODE = "edit";

/** The display a query parameter asks for; the graph unless it says `list`. */
export function processDisplayOf(parameter: string | null): ProcessDisplay {
  return parameter === "list" ? "list" : "graph";
}

import type { WorkflowInputSummary } from "../../../../api/content/workflowsApi";

/**
 * The text values a page offered for a Run (`RunIntent.inputValues`), for the inputs the picked
 * Workflow declares by those names; `null` when none fits, so the start keeps its empty values.
 */
export function offeredValues(
  inputs: readonly WorkflowInputSummary[],
  offered: Readonly<Record<string, string>> | undefined,
): Readonly<Record<string, string>> | null {
  if (offered === undefined) return null;
  const named = inputs.flatMap((input) =>
    Object.hasOwn(offered, input.name) ? [[input.name, offered[input.name] ?? ""] as const] : [],
  );
  return named.length === 0 ? null : Object.fromEntries(named);
}

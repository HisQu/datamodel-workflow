import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { FieldChange } from "../../../shared/diff/fieldDiff";
import { inputLabel } from "../../processAuthoring";
import { defaultChanges } from "./workflowChanges";

/** The defaults that differ, by input label in the reader's language; a label two inputs share adds the step input. */
export function defaultFieldChanges(before: WorkflowContent, after: WorkflowContent, language?: string): FieldChange[] {
  const inputs = [before, after].flatMap((content) =>
    (content.declared_inputs ?? []).map(({ name, destination }) => ({
      destination,
      label: inputLabel(content, name, language) ?? destination,
    })),
  );
  return defaultChanges(before.declared_inputs, after.declared_inputs).map((change) => {
    const { destination } = change;
    const label = inputs.findLast((input) => input.destination === destination)?.label ?? destination;
    const shared = inputs.some((input) => input.label === label && input.destination !== destination);
    const path = shared ? `${label} (${destination})` : label;
    if (change.kind === "defaultChanged") return { ...change, path, kind: "changed" };
    return change.kind === "defaultAdded"
      ? { path, kind: "added", before: undefined, after: change.value }
      : { path, kind: "removed", before: change.value, after: undefined };
  });
}

import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { FieldChange } from "../../../shared/diff/fieldDiff";
import { inputLabel } from "../../processAuthoring";
import { defaultChanges } from "./workflowChanges";

/** The defaults that differ, by input label in the reader's language; a label two share adds the step input. */
export function defaultFieldChanges(before: WorkflowContent, after: WorkflowContent, language?: string): FieldChange[] {
  const labelOf = (content: WorkflowContent, destination: string) => {
    const name = content.declared_inputs?.find((input) => input.destination === destination)?.name ?? "";
    return inputLabel(content, name, language) ?? destination;
  };
  const changes = defaultChanges(before.declared_inputs, after.declared_inputs);
  const labels = changes.map((change) =>
    labelOf(change.kind === "defaultRemoved" ? before : after, change.destination),
  );
  return changes.map((change, index) => {
    const label = labels[index] ?? change.destination;
    const path = labels.filter((other) => other === label).length > 1 ? `${label} (${change.destination})` : label;
    if (change.kind === "defaultChanged") return { ...change, path, kind: "changed" };
    return change.kind === "defaultAdded"
      ? { path, kind: "added", before: undefined, after: change.value }
      : { path, kind: "removed", before: change.value, after: undefined };
  });
}

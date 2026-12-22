import { unlisted, type Decision } from "../../../api/access/decisions";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";
import { servedProjectDecision, useProjects } from "../../../projects/projectContext";
import { useHerePath, useShippedWorkflow, useThreadPreparation } from "../../threads";

/** The input of the import Workflow that names the files to pin as new items, one `<path> as <kind>` per line. */
export const FILES_TO_PIN_INPUT = "add";

export interface ImportRun {
  /** The read of the project's import Workflow, for its loading, failure and retry. */
  readonly shipped: ReturnType<typeof useShippedWorkflow>;
  /** The Workflow; `null` when the project's pinned library ships none, `undefined` until it is read. */
  readonly workflow: WorkflowSummary | null | undefined;
  /** Who may start it: the server's `propose_change` decision, and not offered while that is unknown. */
  readonly starting: Decision;
  /** Prepares the Run at `contentVersion` in a new tab with these inputs; nothing until the Workflow is read. */
  readonly prepare: (contentVersion: string, inputValues: Readonly<Record<string, string>>) => void;
}

/**
 * The one preparation of a Run of the project's import Workflow (purpose `import_upstream`), read once for the page:
 * "Check for a new version" names the version line, "Add as a module" none, so the Run's preparation asks for the
 * files to pin (ADR-0026 D6: work starts as a Run).
 */
export function useImportRun(projectId: string): ImportRun {
  const shipped = useShippedWorkflow(projectId, "import_upstream");
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const starting = servedProjectDecision(useProjects(), projectId, "propose_change") ?? unlisted(projectId);
  const workflow = shipped.state.status === "loaded" ? shipped.state.value.workflow : undefined;
  const prepare = (contentVersion: string, inputValues: Readonly<Record<string, string>>) => {
    if (workflow == null) return;
    preparation.prepare(
      {
        kind: "run",
        projectId,
        returnTo: here,
        workflow: workflow.reference,
        contentVersion,
        entries: [],
        corpusVersion: null,
        inputValues,
      },
      { placement: "newTab" },
    );
  };
  return { shipped, workflow, starting, prepare };
}

/** Whether the Workflow takes the files to pin: a library version before it took them has the purpose without it. */
export function pinsFiles(workflow: WorkflowSummary): boolean {
  return workflow.inputs.some((input) => input.name === FILES_TO_PIN_INPUT);
}

import type { Decision } from "../../../api/access/decisions";
import { servedProjectDecision, useProjects } from "../../../projects/projectContext";
import { useHerePath, useShippedWorkflow, useThreadPreparation } from "../../threads";

export interface ImportRun {
  /** The project's import Workflow; `null` when its pinned library ships none, `undefined` while that loads. */
  readonly workflow: string | null | undefined;
  readonly shipped: ReturnType<typeof useShippedWorkflow>;
  /** Who may start it: the server's `propose_change` decision; `undefined` until the project is read. */
  readonly starting: Decision | undefined;
  /** Prepares the Run in a new tab with these inputs, as the person wrote them; nothing while no Workflow is known. */
  readonly prepare: (inputValues: Readonly<Record<string, string>>) => void;
}

/**
 * The one preparation of a Run of the project's import Workflow (purpose `import_upstream`) at the model version
 * `contentVersion`, which the Run binds: "Check for a new version" names the version line, "Add as a module" none,
 * so the Run's preparation asks for the files to pin (ADR-0026 D6: work starts as a Run).
 */
export function useImportRun(projectId: string, contentVersion: string): ImportRun {
  const shipped = useShippedWorkflow(projectId, "import_upstream");
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const starting = servedProjectDecision(useProjects(), projectId, "propose_change") ?? undefined;
  const workflow = shipped.state.status === "loaded" ? (shipped.state.value.workflow?.reference ?? null) : undefined;
  const prepare = (inputValues: Readonly<Record<string, string>>) => {
    if (workflow == null) return;
    preparation.prepare(
      {
        kind: "run",
        projectId,
        returnTo: here,
        workflow,
        contentVersion,
        entries: [],
        corpusVersion: null,
        inputValues,
      },
      { placement: "newTab" },
    );
  };
  return { workflow, shipped, starting, prepare };
}

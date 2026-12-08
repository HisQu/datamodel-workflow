import { useEffect, useState } from "react";
import { previewScope, type PreviewedWorkflow, type SourceScope } from "../../../../../api/threads/batchesApi";
import { loadAfterTypingPause, type PausedLoadState } from "../../../../../shared/loading/afterTypingPause";

export type UnitsTaken = { readonly status: "idle" } | { readonly status: "loading" } | PausedLoadState<boolean | null>;

const IDLE: UnitsTaken = { status: "idle" };
const LOADING: UnitsTaken = { status: "loading" };

/**
 * Whether the Workflow a batch would run takes each unit it binds a child Run to as that Run's subject, as the server's
 * batch planning decides it before it plans one (SB-21, F101): Start waits for it. Read again once typing settles.
 * `idle` while no batch scope or Workflow is chosen. `scope` and `runs` keep their identity while unchanged.
 */
export function useUnitsTaken(projectId: string, corpusVersion: string | null, scope: SourceScope | null, runs: PreviewedWorkflow | null): UnitsTaken {
  const request = corpusVersion === null || scope === null || runs === null ? null : JSON.stringify([projectId, corpusVersion, scope, runs]);
  const [answer, setAnswer] = useState<{ readonly request: string; readonly answer: PausedLoadState<boolean | null> } | null>(null);
  useEffect(() => {
    if (request === null || corpusVersion === null || scope === null || runs === null) return undefined;
    return loadAfterTypingPause(
      async (signal) => (await previewScope(projectId, corpusVersion, scope, signal, runs)).workflowTakesUnits,
      (next) => { setAnswer({ request, answer: next }); },
    );
  }, [request, projectId, corpusVersion, scope, runs]);
  if (request === null) return IDLE;
  return answer?.request === request ? answer.answer : LOADING;
}

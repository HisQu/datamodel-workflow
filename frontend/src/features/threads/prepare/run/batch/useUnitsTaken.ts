import { useEffect, useState } from "react";
import {
  previewScope,
  type PreviewedWorkflow,
  type ScopePreview,
  type SourceScope,
} from "../../../../../api/threads/batchesApi";
import { loadAfterTypingPause, type PausedLoadState } from "../../../../../shared/loading/afterTypingPause";

export type UnitsTaken = { readonly status: "idle" } | { readonly status: "loading" } | PausedLoadState<ScopePreview>;

const IDLE: UnitsTaken = { status: "idle" };
const LOADING: UnitsTaken = { status: "loading" };

/**
 * The units a batch would bind its child Runs to, and whether its Workflow takes each as that Run's subject, as the
 * server's batch planning decides it before it plans one (SB-21, F101): Start waits for both. Read again once typing
 * settles, or on `retry`. `idle` while no batch scope or Workflow is chosen. `scope` and `runs` keep their identity
 * while unchanged.
 */
export function useUnitsTaken(
  projectId: string,
  corpusVersion: string | null,
  scope: SourceScope | null,
  runs: PreviewedWorkflow | null,
): { readonly answer: UnitsTaken; readonly retry: () => void } {
  const [attempt, setAttempt] = useState(0);
  const request =
    corpusVersion === null || scope === null || runs === null
      ? null
      : JSON.stringify([projectId, corpusVersion, scope, runs, attempt]);
  const [answer, setAnswer] = useState<{
    readonly request: string;
    readonly answer: PausedLoadState<ScopePreview>;
  } | null>(null);
  useEffect(() => {
    if (request === null || corpusVersion === null || scope === null || runs === null) return undefined;
    return loadAfterTypingPause(
      (signal) => previewScope(projectId, corpusVersion, scope, signal, runs),
      (next) => {
        setAnswer({ request, answer: next });
      },
    );
  }, [request, projectId, corpusVersion, scope, runs]);
  const retry = () => {
    setAttempt((was) => was + 1);
  };
  if (request === null) return { answer: IDLE, retry };
  return { answer: answer?.request === request ? answer.answer : LOADING, retry };
}

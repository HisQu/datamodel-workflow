import { useCallback } from "react";
import { itemIdOf } from "../../../api/content/processDefinitions";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { listForks } from "../../../api/threads/threadsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { lackedRunPermission, type ActionDecision } from "./viewerActions";

/**
 * The Run's forks, read once per Run page: the header lists them, and a step its host can't answer says where one of
 * them went on. `null` while they load, or where they couldn't be read; nothing then claims a fork finished.
 */
export function useThreadForks(threadId: string): readonly ThreadSummary[] | null {
  const load = useCallback((signal: AbortSignal) => listForks(threadId, signal), [threadId]);
  const { state } = useLoad(load);
  return state.status === "loaded" ? state.value : null;
}

/**
 * A fork that completed the process schema the Run follows, in any of its versions, as its own projection says; `null`
 * where none has, or while the forks are unknown (the walk on d0763d1ea, fault 2). Pure.
 */
function completedFork(forks: readonly ThreadSummary[] | null, workflow: string | null): ThreadSummary | null {
  if (forks == null || workflow === null) return null;
  const item = itemIdOf(workflow);
  return (
    forks.find((fork) => {
      const followed = fork.projection.workflow;
      return followed != null && followed.completed && itemIdOf(followed.reference) === item;
    }) ?? null
  );
}

/**
 * The fork that went on where the Run's waiting step is held: its host can't answer it (`host_lacks_permission`, or the
 * host's own lack of what the process schema needs), and a fork completed that process schema. The step leads with it
 * and the header's badge says so; an answerable step has none (Sol on e0eb24fe2). Pure.
 */
export function forkPastHeldStep(
  answering: ActionDecision,
  viewerIsHost: boolean,
  projectId: string,
  forks: readonly ThreadSummary[] | null,
  workflow: string | null,
): ThreadSummary | null {
  const held =
    answering.refusal === "host_lacks_permission" ||
    (viewerIsHost && lackedRunPermission(answering, projectId) !== undefined);
  return held ? completedFork(forks, workflow) : null;
}

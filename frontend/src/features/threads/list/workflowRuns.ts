import { itemIdOf } from "../../../api/content/processDefinitions";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";

/**
 * The Runs of a Workflow (#192): those of `runs` that follow it now, at any of its versions,
 * as module C projects what a Run follows; one that switched away (F126) no longer does.
 * `workflow` is one version of it. The list keeps its order. Pure.
 */
export function runsOfWorkflow(runs: readonly ThreadSummary[], workflow: string): readonly ThreadSummary[] {
  const item = itemIdOf(workflow);
  return runs.filter((run) => {
    const followed = run.projection.workflow;
    return followed?.active === true && itemIdOf(followed.reference) === item;
  });
}

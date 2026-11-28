import { itemIdOf } from "../../../api/content/processDefinitions";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { byRecentActivity, type ProjectThreadList } from "./projectThreads";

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

/**
 * What the sidebar lists, filtered by `workflow` (#192): the Runs of it module C read over HTTP, beyond the project's
 * newest page, kept current by the followed list while it is: that list is newer for the Runs it holds, so it adds one
 * just started and drops one that switched away. `null` until the read arrives. Pure.
 */
export function shownRunsOfWorkflow(
  readOverHttp: readonly ThreadSummary[] | null,
  followed: ProjectThreadList | undefined,
  workflow: string,
): readonly ThreadSummary[] | null {
  const live = followed?.delivery === "following" ? followed.threads : null;
  if (readOverHttp === null || live === null) return readOverHttp;
  const current = new Set(live.map((run) => run.threadId));
  return [...runsOfWorkflow(live, workflow), ...readOverHttp.filter((run) => !current.has(run.threadId))].toSorted(byRecentActivity);
}

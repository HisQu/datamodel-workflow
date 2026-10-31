import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import ThreadStatusBadge from "../status/ThreadStatusBadge";

interface RunGraphHeaderProps {
  readonly overview: ThreadOverview;
  /** The name of the Workflow the Run follows; `null` while it loads, or for a free Run. */
  readonly workflowName: string | null;
}

/**
 * The run graph's header, which the Workflow graph never has (F131): the Run's title, which
 * opens its Run view beside, its status as module C says it, and the Workflow it follows,
 * which opens the Workflow graph.
 */
export default function RunGraphHeader({ overview, workflowName }: RunGraphHeaderProps) {
  const { t } = useTranslation();
  return (
    <header className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <h2 className="app-title text-xl font-bold">
        <WorkspaceLink route={appPaths.thread(overview.threadId)} placement="beside" className="app-link" title={t("threads.runGraph.openRun")}>
          {overview.title}
        </WorkspaceLink>
      </h2>
      <ThreadStatusBadge status={overview.projection.display_status} />
      {overview.workflow === null || workflowName === null ? null : (
        <Link to={appPaths.workflow(overview.workflow)} className="app-link text-sm underline">
          {t("threads.runGraph.workflow", { name: workflowName })}
        </Link>
      )}
    </header>
  );
}

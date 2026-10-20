import { lazy, Suspense, useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import AppButton from "../../../ui/buttons/AppButton";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { classNames } from "../../../ui/styles/classNames";
import type { LoadedProcess } from "../data/processCatalogue";
import { GraphActionsContext, type GraphActions } from "../graph/graphActions";
import { graphProgress } from "../model/graphProgress";
import { expandableNodeIds, workflowGraph } from "../model/workflowGraph";
import WorkflowOutline from "../outline/WorkflowOutline";
import { PROCESS_DISPLAYS, type ProcessDisplay } from "./processDisplay";

interface ProcessViewProps {
  process: LoadedProcess;
  display: ProcessDisplay;
  onDisplayChange: (display: ProcessDisplay) => void;
  /** A Thread's step progress by flattened key, for the live overlay; `null` outside a Thread. */
  progress: Readonly<Record<string, StepProgressState>> | null;
  /** In a Thread: the address of a step's latest entry, or `null` while it has none. */
  stepLinkInThread: ((progressKey: string) => string | null) | null;
  graphClassName?: string;
  /** The graph canvas is as tall as the graph, within bounds; otherwise `graphClassName` sizes it. */
  graphFitsHeight?: boolean;
}

const NO_PROGRESS = new Map<string, StepProgressState>();

// React Flow loads with the first graph shown, not with the app.
const WorkflowGraphView = lazy(() => import("../graph/WorkflowGraphView"));

/**
 * A Workflow as the user first sees it: the main pipeline, every input closed (P-14).
 * The user opens inputs one by one, or all at once, and can switch to the list view.
 */
export default function ProcessView({ process, display, onDisplayChange, progress, stepLinkInThread, graphClassName, graphFitsHeight = false }: ProcessViewProps) {
  const { t } = useTranslation();
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(() => new Set());
  const graph = useMemo(() => workflowGraph(process.workflow, process.catalogue, expanded), [process, expanded]);
  const allExpandable = useMemo(() => expandableNodeIds(process.workflow, process.catalogue), [process]);
  const states = useMemo(() => (progress === null ? NO_PROGRESS : graphProgress(graph, progress)), [graph, progress]);

  const toggle = useCallback((nodeId: string) => {
    setExpanded((current) => {
      const next = new Set(current);
      if (!next.delete(nodeId)) {
        next.add(nodeId);
      }
      return next;
    });
  }, []);
  const actions = useMemo<GraphActions>(() => ({ toggle, stepLinkInThread }), [toggle, stepLinkInThread]);
  const allOpen = allExpandable.size > 0 && [...allExpandable].every((id) => expanded.has(id));

  return (
    <GraphActionsContext.Provider value={actions}>
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex gap-1" role="tablist" aria-label={t("workflows.view.display")}>
            {PROCESS_DISPLAYS.map((candidate) => (
              <button
                key={candidate}
                type="button"
                role="tab"
                aria-selected={candidate === display}
                className={classNames("app-page-switcher-button rounded px-3 py-1 text-xs", candidate === display ? "app-nav-item-active" : "")}
                onClick={() => {
                  onDisplayChange(candidate);
                }}
              >
                {t(`workflows.view.displays.${candidate}`)}
              </button>
            ))}
          </div>
          {allExpandable.size === 0 ? null : (
            <AppButton
              variant="ghost"
              size="xs"
              onClick={() => {
                setExpanded(allOpen ? new Set() : allExpandable);
              }}
            >
              {allOpen ? t("workflows.view.collapseAll") : t("workflows.view.expandAll")}
            </AppButton>
          )}
          <span className="app-text-muted text-xs">{t("workflows.view.legend")}</span>
        </div>
        {display === "graph" ? (
          <Suspense fallback={<LoadingIndicator label={t("workflows.view.loading")} className="py-10" />}>
            <WorkflowGraphView graph={graph} states={states} className={graphClassName ?? "app-card h-[32rem] overflow-hidden"} fitHeight={graphFitsHeight} />
          </Suspense>
        ) : (
          <WorkflowOutline graph={graph} states={states} />
        )}
      </div>
    </GraphActionsContext.Provider>
  );
}

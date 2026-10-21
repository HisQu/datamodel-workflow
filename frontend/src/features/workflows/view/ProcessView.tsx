import { lazy, Suspense, useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import AppButton from "../../../ui/buttons/AppButton";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import type { LoadedProcess } from "../data/processCatalogue";
import type { CanvasSizing } from "../graph/WorkflowGraphView";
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
  /** How tall the graph's canvas is (`WorkflowGraphView`). */
  canvas: CanvasSizing;
  /** The project whose content the context map reads; without it the view offers none. */
  contextProjectId?: string | null;
}

const NO_PROGRESS = new Map<string, StepProgressState>();

// React Flow loads with the first graph shown, not with the app.
const WorkflowGraphView = lazy(() => import("../graph/WorkflowGraphView"));
const ContextGraphView = lazy(() => import("../context/ContextGraphView"));

/**
 * A Workflow as the user first sees it: the main pipeline, every input closed (P-14).
 * The user opens inputs one by one, or all at once, and can switch to the list view.
 */
export default function ProcessView({ process, display, onDisplayChange, progress, stepLinkInThread, canvas, contextProjectId = null }: ProcessViewProps) {
  const { t } = useTranslation();
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(() => new Set());
  const [showContext, setShowContext] = useState(false);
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
          <div className="app-page-switcher app-flow-display-tabs flex" role="tablist" aria-label={t("workflows.view.display")}>
            {PROCESS_DISPLAYS.map((candidate) => (
              <button
                key={candidate}
                type="button"
                role="tab"
                aria-selected={candidate === display}
                className="app-page-switcher-button px-3 py-1 text-xs"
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
              variant="secondary"
              size="xs"
              onClick={() => {
                setExpanded(allOpen ? new Set() : allExpandable);
              }}
            >
              {allOpen ? t("workflows.view.collapseAll") : t("workflows.view.expandAll")}
            </AppButton>
          )}
          {display === "graph" && contextProjectId !== null ? (
            <AppButton
              variant={showContext ? "primary" : "secondary"}
              size="xs"
              aria-pressed={showContext}
              onClick={() => {
                setShowContext(!showContext);
              }}
            >
              {t("workflows.context.toggle")}
            </AppButton>
          ) : null}
          {display === "graph" ? <span className="app-text-muted text-xs">{t("workflows.view.legend")}</span> : null}
        </div>
        {display === "graph" ? (
          <Suspense fallback={<LoadingIndicator label={t("workflows.view.loading")} className="py-10" />}>
            {showContext && contextProjectId !== null ? (
              <ContextGraphView projectId={contextProjectId} process={process} graph={graph} states={states} canvas={canvas} />
            ) : (
              <WorkflowGraphView graph={graph} states={states} className="app-card overflow-hidden" sizing={canvas} />
            )}
          </Suspense>
        ) : (
          <WorkflowOutline graph={graph} states={states} />
        )}
      </div>
    </GraphActionsContext.Provider>
  );
}

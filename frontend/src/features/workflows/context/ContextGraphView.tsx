import { lazy, Suspense, useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import type { LoadedProcess } from "../data/processCatalogue";
import type { GraphDensity } from "../model/cardGeometry";
import type { CanvasSizing } from "../graph/WorkflowCanvas";
import type { WorkflowGraph } from "../model/workflowGraph";
import { contextEntries, numberedStepReferences } from "./contextEntries";
import ContextPanel from "./ContextPanel";
import { cardLine } from "./contextText";
import { loadContextSources } from "./loadContextSources";

const WorkflowCanvas = lazy(() => import("../graph/WorkflowCanvas"));

interface ContextGraphViewProps {
  projectId: string;
  process: LoadedProcess;
  graph: WorkflowGraph;
  states: ReadonlyMap<string, StepProgressState>;
  canvas: CanvasSizing;
  density: GraphDensity;
  opened: ReadonlySet<string>;
  stepLinkInThread: ((progressKey: string) => string | null) | null;
}

/**
 * The graph with the context map (workflows.md, As built: resources and context): each step
 * card names its known tokens or its tool's model use and timeout, and the panel beside the
 * canvas says, step by step, what is read and how.
 */
export default function ContextGraphView({ projectId, process, graph, states, canvas, density, opened, stepLinkInThread }: ContextGraphViewProps) {
  const { t, i18n } = useTranslation();
  const load = useCallback((signal: AbortSignal) => loadContextSources(projectId, process.catalogue, numberedStepReferences(process), signal), [projectId, process]);
  const { state, reload } = useLoad(load);
  const entries = useMemo(() => (state.status === "loaded" ? contextEntries(process, state.value) : []), [state, process]);
  const lines = useMemo(
    () => new Map(entries.flatMap((entry) => {
      const line = entry.context === null ? null : cardLine(entry.context, t, i18n.resolvedLanguage);
      return line === null ? [] : [[entry.nodeId, line] as const];
    })),
    [entries, t, i18n.resolvedLanguage],
  );
  return (
    <div className="flex items-start gap-2">
      <div className="min-w-0 flex-1">
        <Suspense fallback={<LoadingIndicator label={t("workflows.view.loading")} className="py-10" />}>
          <WorkflowCanvas graph={graph} catalogue={process.catalogue} states={states} className="app-card overflow-hidden" sizing={canvas} density={density} opened={opened} cardLines={lines} stepLinkInThread={stepLinkInThread} />
        </Suspense>
      </div>
      {state.status === "loading" ? <LoadingIndicator label={t("workflows.context.loading")} className="app-context-panel py-10" /> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} className="app-context-panel" /> : null}
      {state.status === "loaded" ? <ContextPanel entries={entries} /> : null}
    </div>
  );
}

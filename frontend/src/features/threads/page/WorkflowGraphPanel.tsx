import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import type { LoadHandle } from "../../../shared/loading/useLoad";
import type { LoadedProcess } from "../../workflows/data/processCatalogue";
import type { ProcessDisplay } from "../../workflows/view/processDisplay";
import ProcessView from "../../workflows/view/ProcessView";
import { latestEntryOfStep } from "./stepEntries";
import LoadStatus from "../../../ui/feedback/LoadStatus";

interface WorkflowGraphPanelProps {
  threadId: string;
  /** The Thread's Workflow, read once for the page. */
  process: LoadHandle<LoadedProcess | null>;
  progress: Readonly<Record<string, StepProgressState>>;
  entries: readonly ThreadEntry[];
}

/**
 * The Thread's Workflow as a graph with each step's live progress on it (P-14 "Thread
 * overlay"). Progress comes from the Thread's live state, so the graph follows the run;
 * each step links to its latest entry in the log.
 */
export default function WorkflowGraphPanel({ threadId, process, progress, entries }: WorkflowGraphPanelProps) {
  const { t } = useTranslation();
  const [display, setDisplay] = useState<ProcessDisplay>("graph");
  const stepLinkInThread = useCallback(
    (progressKey: string) => {
      const entry = latestEntryOfStep(entries, progressKey);
      return entry === null ? null : appPaths.thread(threadId, entry);
    },
    [entries, threadId],
  );

  const { state, reload } = process;
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("workflows.view.loading")} loadingClassName="py-4" onRetry={reload} compact />;
  if (state.value === null) {
    return null;
  }
  return (
    <ProcessView
      process={state.value}
      display={display}
      onDisplayChange={setDisplay}
      progress={progress}
      stepLinkInThread={stepLinkInThread}
      canvas="content"
    />
  );
}

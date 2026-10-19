import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { useProcess } from "../../workflows/data/useProcess";
import type { ProcessDisplay } from "../../workflows/view/processDisplay";
import ProcessView from "../../workflows/view/ProcessView";
import { latestEntryOfStep } from "./stepEntries";

interface WorkflowGraphPanelProps {
  threadId: string;
  /** The Thread's Workflow `VersionRef`. */
  workflow: string;
  progress: Readonly<Record<string, StepProgressState>>;
  entries: readonly ThreadEntry[];
}

/**
 * The Thread's Workflow as a graph with each step's live progress on it (P-14 "Thread
 * overlay"). Progress comes from the Thread's live state, so the graph follows the run;
 * each step links to its latest entry in the log.
 */
export default function WorkflowGraphPanel({ threadId, workflow, progress, entries }: WorkflowGraphPanelProps) {
  const { t } = useTranslation();
  const [display, setDisplay] = useState<ProcessDisplay>("graph");
  const { state, reload } = useProcess(workflow);
  const stepLinkInThread = useCallback(
    (progressKey: string) => {
      const entry = latestEntryOfStep(entries, progressKey);
      return entry === null ? null : appPaths.thread(threadId, entry);
    },
    [entries, threadId],
  );

  if (state.status === "loading") {
    return <LoadingIndicator label={t("workflows.view.loading")} className="py-4" />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  }
  return (
    <ProcessView
      process={state.value}
      display={display}
      onDisplayChange={setDisplay}
      progress={progress}
      stepLinkInThread={stepLinkInThread}
      graphClassName="app-card h-80 overflow-hidden"
    />
  );
}

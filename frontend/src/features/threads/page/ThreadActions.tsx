import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { ViewerActionName } from "../../../api/threads/liveMessages";
import { reopenThread } from "../../../api/threads/threadHostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ForkIcon from "../../../ui/icons/ForkIcon";
import { appPaths } from "../../../shared/routing/appPaths";
import { useThreadPreparation, type RunIntent } from "../prepare";
import SaveAsWorkflowDialog from "../../workflowSaving/SaveAsWorkflowDialog";
import type { MemberCandidate } from "../hosting/HandOffDialog";
import { notifyThreadListChanged } from "../data/threadListEvents";
import HandOffDialog from "../hosting/HandOffDialog";
import RemoveRunDialog from "../removal/RemoveRunDialog";
import { threadActionLayout, type ThreadAction } from "./threadActionLayout";
import { useThreadContext } from "./threadPageContext";
import { allows, latestForkOffer } from "./viewerActions";
import type { StepRunner } from "./useStepRunner";

interface ThreadActionsProps {
  lastEntryNumber: number;
  members: readonly MemberCandidate[];
  /** Leaves the Workflow, or resumes it (T-7). */
  runner: StepRunner;
}

type OpenDialog = "handOff" | "saveAsWorkflow" | "remove" | null;

/**
 * What can be done with the Thread, each one button on the header's row (F67): Fork, Save as
 * Workflow, Run on many documents, Hand off, leaving or resuming the Workflow (T-7, T-9), and
 * removing it with everything it wrote (Johannes, 3 Nov). Where it runs, and on which agent, is
 * the hosting line's (F55); what shows beside the Thread is the split view's, through the top
 * bar (F34, WA-10).
 */
export default function ThreadActions({ lastEntryNumber, members, runner }: ThreadActionsProps) {
  const { t } = useTranslation();
  const { threadId, overview, onForkAt, stepName } = useThreadContext();
  // Module C's decisions for this viewer (W-22 slice 4).
  const may = (action: ViewerActionName) => allows(overview.viewer, action);
  const [dialog, setDialog] = useState<OpenDialog>(null);
  const { state, submit } = useSubmission();
  const preparation = useThreadPreparation();
  // A batch starts in the Run's preparation with this vetted Run's Workflow, versions and settings (UC-8, SB-21).
  const batchIntent: RunIntent | null =
    may("run_on_many") && overview.workflow !== null && overview.bindings.corpus_version !== null
      ? {
          kind: "run",
          projectId: overview.projectId,
          returnTo: appPaths.thread(threadId),
          workflow: overview.workflow,
          contentVersion: overview.bindings.content_version,
          entries: [],
          corpusVersion: null,
          batchFrom: {
            title: overview.title,
            settings: overview.settings,
            corpusVersion: overview.bindings.corpus_version,
          },
        }
      : null;
  const forkOffer = latestForkOffer(overview.viewer, onForkAt !== null);
  const layout = threadActionLayout({
    reopen: may("reopen"),
    fork: forkOffer !== null,
    saveAsWorkflow: may("save_as_workflow"),
    runOnManyDocuments: batchIntent !== null,
    handOff: may("offer_hosting"),
    leaveWorkflow: may("leave_workflow"),
    resumeWorkflow: may("resume_workflow"),
    remove: may("remove"),
    forkLeads: forkOffer === "leading",
  });
  const runnerBusy = runner.state.status === "submitting";

  const act = (action: ThreadAction) => {
    switch (action) {
      case "reopen":
        submit(async () => {
          await reopenThread(threadId);
          notifyThreadListChanged();
        });
        return;
      case "fork":
        onForkAt?.(lastEntryNumber);
        return;
      case "runOnManyDocuments":
        if (batchIntent !== null) preparation.prepare(batchIntent);
        return;
      case "saveAsWorkflow":
      case "handOff":
      case "remove":
        setDialog(action);
        return;
      case "leaveWorkflow":
        runner.act("left", null);
        return;
      case "resumeWorkflow":
        runner.act("resumed", null);
    }
  };
  const disabled = (action: ThreadAction) =>
    action === "reopen"
      ? state.status === "submitting"
      : (action === "leaveWorkflow" || action === "resumeWorkflow") && runnerBusy;

  return (
    <>
      {layout.actions.map((action) => (
        <AppButton
          key={action}
          variant={action === "remove" ? "danger" : layout.leading === action ? "primary" : "secondary"}
          size="xs"
          disabled={disabled(action)}
          title={action === "fork" ? t("threads.fork.explanation") : undefined}
          onClick={() => {
            act(action);
          }}
        >
          {action === "fork" ? <ForkIcon /> : null}
          {t(ACTION_LABEL_KEYS[action])}
        </AppButton>
      ))}
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} className="w-full text-xs" /> : null}
      {dialog === "handOff" ? (
        <HandOffDialog
          members={members}
          lastEntryNumber={lastEntryNumber}
          onClose={() => {
            setDialog(null);
          }}
        />
      ) : null}
      {dialog === "saveAsWorkflow" ? (
        <SaveAsWorkflowDialog
          projectId={overview.projectId}
          threadId={threadId}
          stepName={stepName}
          onClose={() => {
            setDialog(null);
          }}
        />
      ) : null}
      {dialog === "remove" ? (
        <RemoveRunDialog
          projectId={overview.projectId}
          threadId={threadId}
          title={overview.title}
          onClose={() => {
            setDialog(null);
          }}
        />
      ) : null}
    </>
  );
}

const ACTION_LABEL_KEYS: Record<ThreadAction, string> = {
  reopen: "threads.actions.reopen",
  fork: "threads.fork.atLatest",
  saveAsWorkflow: "workflowSaving.open",
  runOnManyDocuments: "batches.start.open",
  handOff: "threads.actions.handOff",
  leaveWorkflow: "threads.workflow.leave",
  resumeWorkflow: "threads.workflow.resume",
  remove: "threads.actions.remove",
};

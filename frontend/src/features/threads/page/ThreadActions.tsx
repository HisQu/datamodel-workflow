import { useState } from "react";
import { useTranslation } from "react-i18next";
import { closeThread, detachConnector, reopenThread } from "../../../api/threads/threadHostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ForkIcon from "../../../ui/icons/ForkIcon";
import StartBatchDialog from "../../batches/StartBatchDialog";
import SaveAsWorkflowDialog from "../../workflowSaving/SaveAsWorkflowDialog";
import type { MemberCandidate } from "../composer/mentions";
import { notifyThreadListChanged } from "../data/threadListEvents";
import AttachConnectorDialog from "../hosting/AttachConnectorDialog";
import HandOffDialog from "../hosting/HandOffDialog";
import ActionMenu, { type ActionMenuItem } from "./ActionMenu";
import { threadActionLayout, type ThreadMenuAction, type ThreadPrimaryAction } from "./threadActionLayout";
import { useThreadContext } from "./threadPageContext";

interface ThreadActionsProps {
  lastEntryNumber: number;
  members: readonly MemberCandidate[];
}

type OpenDialog = "attach" | "handOff" | "batch" | "saveAsWorkflow" | null;

/**
 * What can be done with the Thread, by weight (design review item 2): one primary action
 * for its state, Fork, and the rest in "More": the host goes live or offline, changes the
 * agent, hands off and closes or reopens (T-8, T-9). What shows beside the Thread is the
 * split view's job, through the top bar (F34, WA-10).
 */
export default function ThreadActions({ lastEntryNumber, members }: ThreadActionsProps) {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost, onForkAt, mayWrite, openTurn } = useThreadContext();
  const projects = useProjects();
  const [dialog, setDialog] = useState<OpenDialog>(null);
  const { state, submit } = useSubmission();
  const busy = state.status === "submitting";
  // A batch runs this Thread's vetted Workflow, route and profile on its connector (UC-8).
  const batchSource =
    viewerIsHost && overview.workflow !== null && overview.attachedConnector !== null && overview.bindings.corpus_version !== null && overview.settings.route !== null
      ? {
          projectId: overview.projectId,
          threadId,
          title: overview.title,
          workflow: overview.workflow,
          contentVersion: overview.bindings.content_version,
          corpusVersion: overview.bindings.corpus_version,
          threadSettings: overview.settings,
          connectorId: overview.attachedConnector,
        }
      : null;
  const layout = threadActionLayout({
    state: overview.state,
    viewerIsHost,
    mayWrite,
    turnOpen: openTurn !== null,
    mayFork: onForkAt !== null,
    maySaveAsWorkflow: chosenProjectPermits(projects, "propose_change"),
    mayRunOnManyDocuments: batchSource !== null,
  });

  const hosting = (action: (id: string) => Promise<unknown>) => {
    submit(async () => {
      await action(threadId);
      notifyThreadListChanged();
    });
  };

  const runPrimary = (action: ThreadPrimaryAction) => {
    switch (action.kind) {
      case "reopen":
        hosting(reopenThread);
        return;
      case "goLive":
        setDialog("attach");
        return;
    }
  };
  const primaryLabel = (action: ThreadPrimaryAction): string => {
    switch (action.kind) {
      case "reopen":
        return t("threads.actions.reopen");
      case "goLive":
        return t("threads.actions.goLive");
    }
  };
  const menuItem = (action: ThreadMenuAction): ActionMenuItem => {
    const item = (onSelect: () => void, disabled = false) => ({ id: action, label: t(MENU_LABEL_KEYS[action]), onSelect, disabled });
    switch (action) {
      case "goLive":
      case "changeAgent":
        return item(() => { setDialog("attach"); });
      case "goOffline":
        return item(() => { hosting(detachConnector); }, busy);
      case "handOff":
        return item(() => { setDialog("handOff"); });
      case "saveAsWorkflow":
        return item(() => { setDialog("saveAsWorkflow"); });
      case "runOnManyDocuments":
        return item(() => { setDialog("batch"); });
      case "close":
        return item(() => { hosting(closeThread); }, busy);
      case "reopen":
        return item(() => { hosting(reopenThread); }, busy);
    }
  };

  return (
    <>
      {layout.primary === null ? null : (
        <AppButton variant="primary" size="sm" disabled={busy} onClick={() => { if (layout.primary !== null) runPrimary(layout.primary); }}>
          {primaryLabel(layout.primary)}
        </AppButton>
      )}
      {onForkAt === null ? null : (
        <AppButton variant={layout.forkLeads ? "primary" : "secondary"} size="sm" className="gap-1.5" title={t("threads.fork.explanation")} onClick={() => { onForkAt(lastEntryNumber); }}>
          <ForkIcon />
          {t("threads.fork.atLatest")}
        </AppButton>
      )}
      <ActionMenu label={t("threads.actions.more")} items={layout.menu.map(menuItem)} />
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} className="w-full text-xs" /> : null}
      {dialog === "attach" ? <AttachConnectorDialog lastEntryNumber={lastEntryNumber} onClose={() => { setDialog(null); }} /> : null}
      {dialog === "batch" && batchSource !== null ? <StartBatchDialog source={batchSource} onClose={() => { setDialog(null); }} /> : null}
      {dialog === "handOff" ? <HandOffDialog members={members} lastEntryNumber={lastEntryNumber} onClose={() => { setDialog(null); }} /> : null}
      {dialog === "saveAsWorkflow" ? <SaveAsWorkflowDialog threadId={threadId} onClose={() => { setDialog(null); }} /> : null}
    </>
  );
}

const MENU_LABEL_KEYS: Record<ThreadMenuAction, string> = {
  goLive: "threads.actions.goLive",
  changeAgent: "threads.actions.changeAgent",
  goOffline: "threads.actions.detach",
  handOff: "threads.actions.handOff",
  saveAsWorkflow: "workflowSaving.open",
  runOnManyDocuments: "batches.start.open",
  close: "threads.actions.close",
  reopen: "threads.actions.reopen",
};

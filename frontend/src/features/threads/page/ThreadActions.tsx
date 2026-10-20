import { useState } from "react";
import { useTranslation } from "react-i18next";
import { closeThread, detachConnector, reopenThread } from "../../../api/threads/threadHostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import SaveAsWorkflowButton from "../../workflowSaving/SaveAsWorkflowButton";
import StartBatchDialog from "../../batches/StartBatchDialog";
import type { ThreadPageBeside } from "../beside/besidePanes";
import type { MemberCandidate } from "../composer/mentions";
import { notifyThreadListChanged } from "../data/threadListEvents";
import AttachConnectorDialog from "../hosting/AttachConnectorDialog";
import HandOffDialog from "../hosting/HandOffDialog";
import { useThreadContext } from "./threadPageContext";

interface ThreadActionsProps {
  lastEntryNumber: number;
  members: readonly MemberCandidate[];
  /** Panes that can open beside this Thread; `null` where the view itself is beside something. */
  beside: { readonly open: ThreadPageBeside | null; readonly toggle: (pane: ThreadPageBeside) => void } | null;
}

type OpenDialog = "attach" | "handOff" | "batch" | null;

/**
 * What can be done with the Thread: the host attaches or detaches their connector, hands
 * off and closes or reopens (T-8, T-9); anyone who may forks; any view opens the subject
 * document or the ontology beside it (UX §4.4).
 */
export default function ThreadActions({ lastEntryNumber, members, beside }: ThreadActionsProps) {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost, onForkAt } = useThreadContext();
  const [dialog, setDialog] = useState<OpenDialog>(null);
  const { state, submit } = useSubmission();
  const busy = state.status === "submitting";
  const closed = overview.state === "closed";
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

  const hosting = (action: (id: string) => Promise<unknown>) => {
    submit(async () => {
      await action(threadId);
      notifyThreadListChanged();
    });
  };

  return (
    <>
      {viewerIsHost && !closed ? (
        <>
          <AppButton variant="primary" size="sm" onClick={() => { setDialog("attach"); }}>
            {overview.state === "live" ? t("threads.actions.changeAgent") : t("threads.actions.goLive")}
          </AppButton>
          {overview.state === "live" ? (
            <AppButton variant="secondary" size="sm" disabled={busy} onClick={() => { hosting(detachConnector); }}>{t("threads.actions.detach")}</AppButton>
          ) : null}
          <AppButton variant="secondary" size="sm" onClick={() => { setDialog("handOff"); }}>{t("threads.actions.handOff")}</AppButton>
          <AppButton variant="ghost" size="sm" disabled={busy} onClick={() => { hosting(closeThread); }}>{t("threads.actions.close")}</AppButton>
        </>
      ) : null}
      {viewerIsHost && closed ? (
        <AppButton variant="secondary" size="sm" disabled={busy} onClick={() => { hosting(reopenThread); }}>{t("threads.actions.reopen")}</AppButton>
      ) : null}
      {onForkAt === null ? null : (
        <AppButton variant="secondary" size="sm" onClick={() => { onForkAt(lastEntryNumber); }}>{t("threads.fork.atLatest")}</AppButton>
      )}
      <SaveAsWorkflowButton threadId={threadId} />
      {batchSource === null ? null : (
        <AppButton variant="secondary" size="sm" onClick={() => { setDialog("batch"); }}>{t("batches.start.open")}</AppButton>
      )}
      {beside === null ? null : (
        <>
          {overview.bindings.subject === null ? null : (
            <AppButton variant="ghost" size="sm" aria-pressed={beside.open === "source"} onClick={() => { beside.toggle("source"); }}>
              {beside.open === "source" ? t("threads.beside.closeSource") : t("threads.beside.openSource")}
            </AppButton>
          )}
          <AppButton variant="ghost" size="sm" aria-pressed={beside.open === "ontology"} onClick={() => { beside.toggle("ontology"); }}>
            {beside.open === "ontology" ? t("threads.beside.closeOntology") : t("threads.beside.openOntology")}
          </AppButton>
        </>
      )}
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} className="w-full text-xs" /> : null}
      {dialog === "attach" ? <AttachConnectorDialog lastEntryNumber={lastEntryNumber} onClose={() => { setDialog(null); }} /> : null}
      {dialog === "batch" && batchSource !== null ? <StartBatchDialog source={batchSource} onClose={() => { setDialog(null); }} /> : null}
      {dialog === "handOff" ? <HandOffDialog members={members} lastEntryNumber={lastEntryNumber} onClose={() => { setDialog(null); }} /> : null}
    </>
  );
}

import { useCallback, useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { listWorkflows } from "../../../api/content/workflowsApi";
import { newClientKey, postMessage, startThread } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import { readStoredString, writeStoredString } from "../../../shared/storage/storedString";
import AppButton from "../../../ui/buttons/AppButton";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import ModalShell from "../../../ui/overlays/ModalShell";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_LABEL_WITH_SPACING_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { notifyThreadListChanged } from "../../threads/data/threadListEvents";
import { keepFirstMessage } from "../../threads/start/firstMessage";
import { firstMessageOf, type AgentSubject } from "./agentSubject";

/** The prepared text ends where the user goes on writing: focus it there once. */
function placeCaretAtEnd(textarea: HTMLTextAreaElement | null): void {
  if (textarea !== null && document.activeElement !== textarea) {
    textarea.focus();
    textarea.setSelectionRange(textarea.value.length, textarea.value.length);
  }
}

/** The Workflow the user last asked the agent with, such as "Improve this process". */
const LAST_WORKFLOW_KEY = "dmw.authoring.askWorkflow";
const FREE_THREAD = "";

interface AskTheAgentDialogProps {
  projectId: string;
  subject: AgentSubject;
  onClose: () => void;
}

/**
 * "Ask the agent" (authoring-ui.md AU-2): a new Thread about one process item or draft,
 * on the Workflow the user picks (the project's "Improve this process", remembered once
 * chosen) or free. The prepared text names the item at its exact version; in a Workflow
 * it fills the answer of the first step that asks the user, in a free Thread it is sent.
 */
export default function AskTheAgentDialog({ projectId, subject, onClose }: AskTheAgentDialogProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const load = useCallback((signal: AbortSignal) => listWorkflows(projectId, null, signal), [projectId]);
  const { state, reload } = useLoad(load);
  const [chosen, setChosen] = useState<string | null>(null);
  const [text, setText] = useState(() => firstMessageOf(subject, t));
  const [clientRequestId] = useState(newClientKey);
  const submission = useSubmission();

  const remembered = readStoredString(LAST_WORKFLOW_KEY);
  const workflows = state.status === "loaded" ? state.value.workflows : [];
  // The remembered Workflow may have a newer version now: match it by item.
  const rememberedNow = workflows.find((workflow) => remembered !== null && workflow.reference.split("@")[0] === remembered.split("@")[0])?.reference;
  const workflow = chosen ?? rememberedNow ?? FREE_THREAD;

  const start = () => {
    if (state.status !== "loaded") {
      return;
    }
    submission.submit(async () => {
      const picked = workflows.find((candidate) => candidate.reference === workflow) ?? null;
      const thread = await startThread({
        projectId,
        title: t("authoring.ask.threadTitle", { name: subject.name.trim() || t(`reviews.kinds.${subject.itemKind}`) }),
        workflow: picked?.reference ?? null,
        bindings: { content_version: state.value.version, corpus_version: null, subject: null },
        clientRequestId,
      });
      if (picked === null) {
        await postMessage(thread.threadId, { text, mentions: [], clientMessageId: `${clientRequestId}-message` });
      } else {
        keepFirstMessage(thread.threadId, text);
        writeStoredString(LAST_WORKFLOW_KEY, picked.reference);
      }
      notifyThreadListChanged();
      onClose();
      void navigate(appPaths.thread(thread.threadId));
    });
  };

  return createPortal(
    <ModalShell
      title={t("authoring.ask.title")}
      subtitle={t("authoring.ask.subtitle")}
      onClose={onClose}
      closeDisabled={submission.state.status === "submitting"}
      size="2xl"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" onClick={onClose}>{t("common.cancel")}</AppButton>
          <AppButton variant="primary" size="sm" disabled={state.status !== "loaded" || text.trim() === "" || submission.state.status === "submitting"} onClick={start}>
            {t("authoring.ask.start")}
          </AppButton>
        </div>
      }
    >
      <div className="space-y-4">
        {state.status === "loading" ? <LoadingIndicator label={t("workflows.library.loading")} /> : null}
        {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} compact={true} /> : null}
        {state.status === "loaded" ? (
          <label className="block text-sm">
            <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("authoring.ask.workflow")}</span>
            <select className={FORM_SELECT_CLASS} value={workflow} onChange={(event) => { setChosen(event.target.value); }}>
              <option value={FREE_THREAD}>{t("authoring.ask.free")}</option>
              {workflows.map((candidate) => <option key={candidate.reference} value={candidate.reference}>{candidate.name}</option>)}
            </select>
            <span className={`${FORM_HELP_TEXT_CLASS} block`}>{workflow === FREE_THREAD ? t("authoring.ask.freeHint") : t("authoring.ask.workflowHint")}</span>
          </label>
        ) : null}
        <label className="block text-sm">
          <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("authoring.ask.message")}</span>
          <textarea
            className={`${FORM_CONTROL_CLASS} font-mono text-xs`}
            rows={8}
            value={text}
            ref={placeCaretAtEnd}
            onChange={(event) => {
              setText(event.target.value);
            }}
          />
        </label>
        {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} /> : null}
      </div>
    </ModalShell>,
    document.body,
  );
}

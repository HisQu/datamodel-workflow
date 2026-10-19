import { useCallback, useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { listWorkflows } from "../../../api/content/workflowsApi";
import { forkThread, newClientKey } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ModalShell from "../../../ui/overlays/ModalShell";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_LABEL_WITH_SPACING_CLASS } from "../../../ui/styles/formStyles";
import { notifyThreadListChanged } from "../data/threadListEvents";
import { changesVersions, forkOntoNewest, type ForkVersions } from "./forkVersions";

interface ForkDialogProps {
  threadId: string;
  threadTitle: string;
  projectId: string;
  /** The Thread's model version and Workflow now. */
  current: ForkVersions;
  atEntry: number;
  onClose: () => void;
}

/**
 * Fork at an entry (FR-THREAD-2, T-10): a new Thread with the history up to there, hosted by
 * the user and saved until they attach a connector. Nothing runs at a fork. The fork may run
 * on the newest model and Workflow versions, to try a merged change of the process on the
 * same history; the original stays as it was.
 */
export default function ForkDialog({ threadId, threadTitle, projectId, current, atEntry, onClose }: ForkDialogProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const suggested = t("threads.fork.defaultTitle", { title: threadTitle, entry: atEntry });
  const [title, setTitle] = useState("");
  const [onNewest, setOnNewest] = useState(false);
  const [clientRequestId] = useState(newClientKey);
  const { state, submit } = useSubmission();
  const loadLatest = useCallback((signal: AbortSignal) => listWorkflows(projectId, null, signal), [projectId]);
  const { state: latest } = useLoad(loadLatest);
  const newest = latest.status === "loaded" ? forkOntoNewest(current, latest.value) : null;
  const newerExists = newest !== null && changesVersions(current, newest);

  const fork = () => {
    submit(async () => {
      const onto = onNewest && newest !== null ? newest : undefined;
      const created = await forkThread(threadId, { atEntry, title: title.trim() === "" ? suggested : title.trim(), clientRequestId, ...(onto === undefined ? {} : { onto }) });
      notifyThreadListChanged();
      onClose();
      void navigate(appPaths.thread(created.threadId));
    });
  };

  return createPortal(
    <ModalShell title={t("threads.fork.title", { entry: atEntry })} onClose={onClose} size="lg">
      <div className="space-y-4">
        <p className={FORM_HELP_TEXT_CLASS}>{t("threads.fork.explanation")}</p>
        <label className="block text-sm">
          <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.start.threadTitle")}</span>
          <input className={FORM_CONTROL_CLASS} value={title} placeholder={suggested} maxLength={200} onChange={(event) => { setTitle(event.target.value); }} />
        </label>
        {newerExists ? (
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" checked={onNewest} onChange={(event) => { setOnNewest(event.target.checked); }} />
            <span>
              <span className="block">{t("threads.fork.onNewest")}</span>
              <span className={FORM_HELP_TEXT_CLASS}>
                {t("threads.fork.onNewestDetail", { workflow: newest.workflow ?? "–", model: newest.bindings.content_version })}
              </span>
            </span>
          </label>
        ) : null}
        {latest.status === "failed" ? <ErrorNotice error={latest.error} compact={true} /> : null}
        {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" onClick={onClose} disabled={state.status === "submitting"}>{t("common.cancel")}</AppButton>
          <AppButton variant="primary" size="sm" onClick={fork} disabled={state.status === "submitting"}>{t("threads.fork.submit")}</AppButton>
        </div>
      </div>
    </ModalShell>,
    document.body,
  );
}

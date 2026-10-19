import { useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { forkThread, newClientKey } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import ModalShell from "../../../ui/overlays/ModalShell";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_LABEL_WITH_SPACING_CLASS } from "../../../ui/styles/formStyles";
import { notifyThreadListChanged } from "../data/threadListEvents";

interface ForkDialogProps {
  threadId: string;
  threadTitle: string;
  atEntry: number;
  onClose: () => void;
}

/**
 * Fork at an entry (FR-THREAD-2, T-10): a new Thread with the history up to there, hosted by
 * the user and saved until they attach a connector. Nothing runs at a fork.
 */
export default function ForkDialog({ threadId, threadTitle, atEntry, onClose }: ForkDialogProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const suggested = t("threads.fork.defaultTitle", { title: threadTitle, entry: atEntry });
  const [title, setTitle] = useState("");
  const [clientRequestId] = useState(newClientKey);
  const { state, submit } = useSubmission();

  const fork = () => {
    submit(async () => {
      const created = await forkThread(threadId, { atEntry, title: title.trim() === "" ? suggested : title.trim(), clientRequestId });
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

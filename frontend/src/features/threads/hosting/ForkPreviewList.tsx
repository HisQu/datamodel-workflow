import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { previewFork, type ForkChoice, type ForkPreview } from "../../../api/threads/threadsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { FORM_HELP_TEXT_CLASS, FORM_LABEL_WITH_SPACING_CLASS } from "../../../ui/styles/formStyles";
import { NO_STEP_NAMES, stepNamesOf } from "../data/stepNames";
import { useThreadProcess } from "../data/useThreadProcess";
import { previewStepName, stepOutcome } from "./forkVersions";
import KeptInputNoteLine from "./KeptInputNoteLine";

/**
 * What the fork would keep and run (D37), from the server's own fork plan, so the preview
 * and the fork cannot differ: the steps that keep their results, the one that runs from the
 * fork point, and a quiet note on a kept step that read an item which has a newer version now:
 * by the item's name, with the exact versions in the tooltip only.
 */
export default function ForkPreviewList({ threadId, projectId, choice }: { threadId: string; projectId: string; choice: ForkChoice }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => previewFork(threadId, choice, signal), [threadId, choice]);
  const { state } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("threads.fork.preview.loading")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} compact={true} />;
  }
  return state.value.steps.length === 0 ? null : <PreviewSteps preview={state.value} projectId={projectId} />;
}

/** The steps, named by the fork's own Workflow version, not the Thread's (R3-02). */
function PreviewSteps({ preview, projectId }: { preview: ForkPreview; projectId: string }) {
  const { t } = useTranslation();
  const { state: process } = useThreadProcess(preview.workflow, projectId);
  if (process.status === "loading") {
    return <LoadingIndicator label={t("threads.fork.preview.loading")} />;
  }
  const names = process.status === "loaded" && process.value !== null ? stepNamesOf(process.value) : NO_STEP_NAMES;
  return (
    <div className="text-sm">
      <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.fork.preview.title")}</span>
      <ol className="space-y-1">
        {preview.steps.map((step) => (
          <li key={step.stepKey}>
            <span>{previewStepName(names, step) ?? t("threads.fork.preview.unnamedStep")}</span>
            <span className="app-text-muted"> · {t(`threads.fork.preview.${stepOutcome(preview, step)}`)}</span>
            {preview.notes
              .filter((note) => note.stepKey === step.stepKey)
              .map((note) => (
                <KeptInputNoteLine key={`${note.input}:${note.read}`} note={note} className={`block ${FORM_HELP_TEXT_CLASS}`} />
              ))}
          </li>
        ))}
      </ol>
    </div>
  );
}

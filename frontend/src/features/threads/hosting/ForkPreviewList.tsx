import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { previewFork, type ForkChoice, type KeptInputNote } from "../../../api/threads/threadsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { FORM_HELP_TEXT_CLASS, FORM_LABEL_WITH_SPACING_CLASS } from "../../../ui/styles/formStyles";
import { useThreadContext } from "../page/threadPageContext";
import { shortVersion, stepOutcome } from "./forkVersions";

/**
 * What the fork would keep and run (D37), from the server's own fork plan, so the preview
 * and the fork cannot differ: the steps that keep their results, the one that runs from the
 * fork point, and a quiet note on a kept step whose data the fork binds at another version.
 */
export default function ForkPreviewList({ threadId, choice }: { threadId: string; choice: ForkChoice }) {
  const { t } = useTranslation();
  const { stepName } = useThreadContext();
  const load = useCallback((signal: AbortSignal) => previewFork(threadId, choice, signal), [threadId, choice]);
  const { state } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("threads.fork.preview.loading")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} compact={true} />;
  }
  const preview = state.value;
  if (preview.steps.length === 0) {
    return null;
  }
  return (
    <div className="text-sm">
      <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.fork.preview.title")}</span>
      <ol className="space-y-1">
        {preview.steps.map((step) => (
          <li key={step.stepKey}>
            <span>{stepName(step.stepKey)}</span>
            <span className="app-text-muted"> · {t(`threads.fork.preview.${stepOutcome(preview, step)}`)}</span>
            {preview.notes
              .filter((note) => note.stepKey === step.stepKey)
              .map((note) => (
                <p key={`${note.input ?? ""}:${note.read}`} className={FORM_HELP_TEXT_CLASS}>
                  {noteText(t, note)}
                </p>
              ))}
          </li>
        ))}
      </ol>
    </div>
  );
}

function noteText(t: (key: string, values: Record<string, string>) => string, note: KeptInputNote): string {
  const read = shortVersion(note.read);
  const now = shortVersion(note.now);
  return note.input === null ? t("threads.fork.preview.modelNote", { read, now }) : t("threads.fork.preview.inputNote", { input: note.input, read, now });
}

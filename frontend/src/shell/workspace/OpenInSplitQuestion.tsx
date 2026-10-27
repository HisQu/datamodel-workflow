import { useTranslation } from "react-i18next";
import AppButton from "../../ui/buttons/AppButton";
import ModalShell from "../../ui/overlays/ModalShell";

interface OpenInSplitQuestionProps {
  readonly answer: { readonly split: () => void; readonly single: () => void; readonly cancel: () => void };
}

/**
 * The one question when a page would open beside another with the split closed (F31; WA-10;
 * interpretation I-5): Yes opens the split view, × opens the page here, in the single view,
 * and Escape or a click outside cancels the action. The subtitle says what × does, so both
 * choices show.
 */
export default function OpenInSplitQuestion({ answer }: OpenInSplitQuestionProps) {
  const { t } = useTranslation();
  return (
    <ModalShell
      title={t("shell.split.question.title")}
      subtitle={t("shell.split.question.hint")}
      onClose={answer.single}
      onDismiss={answer.cancel}
      closeLabel={t("shell.split.question.single")}
      size="md"
    >
      <div className="flex flex-wrap items-center justify-end gap-2">
        <AppButton type="button" variant="primary" onClick={answer.split}>
          {t("shell.split.question.yes")}
        </AppButton>
      </div>
    </ModalShell>
  );
}

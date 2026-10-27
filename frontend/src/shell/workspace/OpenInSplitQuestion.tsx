import { useTranslation } from "react-i18next";
import AppButton from "../../ui/buttons/AppButton";
import ModalShell from "../../ui/overlays/ModalShell";

interface OpenInSplitQuestionProps {
  readonly answer: { readonly split: () => void; readonly single: () => void; readonly cancel: () => void };
}

/**
 * The one question when a page would open beside another with the split closed (F31, F42;
 * WA-10): two buttons say what they do, "Open here" and "Open beside". ×, Escape and a click
 * outside cancel the action.
 */
export default function OpenInSplitQuestion({ answer }: OpenInSplitQuestionProps) {
  const { t } = useTranslation();
  return (
    <ModalShell title={t("shell.split.question.title")} onClose={answer.cancel} closeOnOutsideClick size="md">
      <div className="flex flex-wrap items-center justify-end gap-2">
        <AppButton type="button" variant="secondary" onClick={answer.single}>
          {t("shell.split.question.here")}
        </AppButton>
        <AppButton type="button" variant="primary" onClick={answer.split}>
          {t("shell.split.question.beside")}
        </AppButton>
      </div>
    </ModalShell>
  );
}

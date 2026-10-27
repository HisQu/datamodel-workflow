import { useTranslation } from "react-i18next";
import ActionMenu, { type ActionMenuItem } from "../ActionMenu";

interface ChangeStepMenuProps {
  /** The step failed: Edit and Swap say they recover it. */
  failed: boolean;
  busy: boolean;
  /** Earlier steps that ran, by key, to run again from. */
  earlier: readonly string[];
  stepName: (stepKey: string) => string;
  onSkip: () => void;
  onEdit: () => void;
  onSwap: () => void;
  onNewStep: () => void;
  onRunAgainFrom: (stepKey: string) => void;
}

/**
 * Everything that changes the current step instead of running it (F56), under one button:
 * skip it, edit it, swap it for another, add a new one, or run again from an earlier step.
 * Each edit opens a Thread (F51, ADR-0031 D2); none opens the Workflow editor.
 */
export default function ChangeStepMenu({ failed, busy, earlier, stepName, onSkip, onEdit, onSwap, onNewStep, onRunAgainFrom }: ChangeStepMenuProps) {
  const { t } = useTranslation();
  const items: ActionMenuItem[] = [
    { id: "skip", label: t("threads.current.skip"), onSelect: onSkip, disabled: busy },
    { id: "edit", label: t(failed ? "threads.current.editAndTryAgain" : "threads.current.edit"), onSelect: onEdit },
    { id: "swap", label: t(failed ? "threads.current.recoveryStep" : "threads.current.swap"), onSelect: onSwap },
    { id: "newStep", label: t("threads.current.newStep"), onSelect: onNewStep },
    ...earlier.map((stepKey) => ({ id: `again:${stepKey}`, label: t("threads.current.runAgainFrom", { step: stepName(stepKey) }), onSelect: () => { onRunAgainFrom(stepKey); }, disabled: busy })),
  ];
  return <ActionMenu label={t("threads.current.change")} items={items} />;
}

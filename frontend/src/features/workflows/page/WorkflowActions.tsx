import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import { appPaths } from "../../../shared/routing/appPaths";
import { editIntent, useThreadPreparation } from "../../threads/prepare";

interface WorkflowActionsProps {
  projectId: string;
  /** The Workflow version shown: `<item id>@<version>`. */
  reference: string;
  name: string;
  onEdit: () => void;
}

/**
 * What the user does with a Workflow version (design review #1). Running it is the page's
 * job: a Thread is a Workflow run, so "Run this Workflow…" prepares a run with this version
 * chosen, in the Thread view beside this page (WA-11). Editing and asking the agent come second.
 */
export default function WorkflowActions({ projectId, reference, name, onEdit }: WorkflowActionsProps) {
  const { t } = useTranslation();
  const preparation = useThreadPreparation();
  return (
    <div className="flex flex-wrap gap-2 pt-1">
      <AppButton variant="primary" size="sm" onClick={() => { preparation.prepare({ kind: "run", projectId, returnTo: appPaths.workflow(reference), workflow: reference, entries: [] }); }}>{t("workflows.view.run")}</AppButton>
      <AppButton variant="secondary" size="sm" onClick={onEdit}>{t("workflows.edit.open")}</AppButton>
      <AppButton variant="secondary" size="sm" onClick={() => { preparation.prepare(editIntent(projectId, { itemKind: "workflow", name, reference }, appPaths.workflow(reference))); }}>{t("authoring.ask.button")}</AppButton>
    </div>
  );
}

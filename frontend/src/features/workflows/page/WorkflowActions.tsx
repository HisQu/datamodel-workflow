import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import { appPaths } from "../../../shared/routing/appPaths";
import { editIntent, useThreadPreparation } from "../../threads/prepare";

interface WorkflowActionsProps {
  projectId: string;
  /** The Workflow version shown: `<item id>@<version>`. */
  reference: string;
  name: string;
}

/**
 * What the user does with a Workflow version (design review #1). Running it is the page's
 * job: a Thread is a Workflow run, so "Run this Workflow…" prepares a run with this version
 * chosen, in the Thread view beside this page (WA-11). Edit comes second ("Bearbeiten …",
 * F116, F113): the Thread view beside this page is the Workflow editor, and its Save runs the
 * "Edit an item" step for provenance (ADR-0031 D2, F51); no choice of how comes first.
 */
export default function WorkflowActions({ projectId, reference, name }: WorkflowActionsProps) {
  const { t } = useTranslation();
  const preparation = useThreadPreparation();
  const returnTo = appPaths.workflow(reference);
  return (
    <div className="flex flex-wrap gap-2 pt-1">
      <AppButton variant="primary" size="sm" onClick={() => { preparation.prepare({ kind: "run", projectId, returnTo, workflow: reference, entries: [], corpusVersion: null }); }}>{t("workflows.view.run")}</AppButton>
      <AppButton variant="secondary" size="sm" onClick={() => { preparation.prepare(editIntent(projectId, { itemKind: "workflow", name, reference }, returnTo, {})); }}>{t("workflows.edit.open")}</AppButton>
    </div>
  );
}

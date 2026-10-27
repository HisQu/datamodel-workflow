import { useState } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import AskTheAgentDialog from "../../processAuthoring/agent/AskTheAgentDialog";
import { appPaths } from "../../../shared/routing/appPaths";
import { useThreadPreparation } from "../../threads/prepare";

/** The dialog the Workflow page has open: none, or asking the agent. */
type OpenDialog = "none" | "ask";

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
  const [dialog, setDialog] = useState<OpenDialog>("none");
  const close = () => {
    setDialog("none");
  };
  return (
    <>
      <div className="flex flex-wrap gap-2 pt-1">
        <AppButton variant="primary" size="sm" onClick={() => { preparation.prepare({ kind: "run", projectId, returnTo: appPaths.workflow(reference), workflow: reference, entries: [] }); }}>{t("workflows.view.run")}</AppButton>
        <AppButton variant="secondary" size="sm" onClick={onEdit}>{t("workflows.edit.open")}</AppButton>
        <AppButton variant="secondary" size="sm" onClick={() => { setDialog("ask"); }}>{t("authoring.ask.button")}</AppButton>
      </div>
      {dialog === "ask" ? <AskTheAgentDialog projectId={projectId} subject={{ kind: "item", itemKind: "workflow", name, reference }} onClose={close} /> : null}
    </>
  );
}

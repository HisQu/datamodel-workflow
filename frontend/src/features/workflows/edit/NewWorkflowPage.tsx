import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { useProjects } from "../../../projects/projectContext";
import { newItemId } from "../../../shared/references/itemIds";
import { AuthoringPage } from "../../processAuthoring";
import { useUserPreferences } from "../../profile";
import { EMPTY_PROCESS_CATALOGUE } from "../data/processCatalogue";
import WorkflowEditor, { type WorkflowBase } from "./WorkflowEditor";

const EMPTY_WORKFLOW: WorkflowContent = {
  kind: "workflow",
  name: "",
  description: "",
  structure: { kind: "sequence" },
  steps: [],
  exports: {},
  derived_from: null,
};

/**
 * `/workflows/new/workflow`: a new Workflow made by hand (F37, audit E3) in the native graph
 * editor every Workflow is edited in (F113): steps added from the picker, ports connected where
 * their types fit, saved into a change set for review like every other draft.
 */
export default function NewWorkflowPage() {
  const { t } = useTranslation();
  const density = useUserPreferences().preferences.workflowGraphDensity;
  const [base] = useState<WorkflowBase>(() => ({ reference: null, itemId: newItemId(), content: EMPTY_WORKFLOW }));
  const { selectedProject } = useProjects();
  const project = selectedProject?.status === "loaded" ? selectedProject.value.project.name : "";
  return (
    <AuthoringPage title={t("workflows.edit.newTitle")} intro={t("workflows.edit.newIntro", { project })}>
      {(projectId, options) => (
        <WorkflowEditor
          projectId={projectId}
          base={base}
          catalogue={EMPTY_PROCESS_CATALOGUE}
          options={options}
          density={density}
        />
      )}
    </AuthoringPage>
  );
}

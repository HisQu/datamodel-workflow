import { useTranslation } from "react-i18next";
import { useProjects } from "../../../projects/projectContext";
import { AuthoringPage } from "../../processAuthoring";
import NewWorkflowEditor from "./NewWorkflowEditor";

/**
 * `/workflows/new/workflow`: a new Workflow made by hand (F37, audit E3) in the native graph
 * editor every Workflow is edited in (F113): steps added from the picker, ports connected where
 * their types fit, saved into a change set for review like every other draft.
 */
export default function NewWorkflowPage() {
  const { t } = useTranslation();
  const { selectedProject } = useProjects();
  const project = selectedProject?.status === "loaded" ? selectedProject.value.project.name : "";
  return (
    <AuthoringPage title={t("workflows.edit.newTitle")} intro={t("workflows.edit.newIntro", { project })}>
      {(projectId, options) => <NewWorkflowEditor projectId={projectId} options={options} />}
    </AuthoringPage>
  );
}

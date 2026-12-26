import { useTranslation } from "react-i18next";
import { useProjects } from "../../../projects/projectContext";
import AuthoringPage from "../AuthoringPage";
import NewItemForm from "../NewItemForm";

/** `/workflows/new/tool`: a new tool written by hand, as its file (P-2). */
export default function NewToolPage() {
  const { t } = useTranslation();
  const { selectedProject } = useProjects();
  const project = selectedProject?.status === "loaded" ? selectedProject.value.project.name : "";
  return (
    <AuthoringPage title={t("authoring.tool.newTitle")} intro={t("authoring.tool.intro", { project })}>
      {(projectId, options) => <NewItemForm item={{ kind: "tool" }} projectId={projectId} options={options} />}
    </AuthoringPage>
  );
}
